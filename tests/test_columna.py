"""Flexocompresión, base de la columna y puntal-tensor (cálculo a mano)."""

import math

import pytest

from geotecnia_nsr10.estructural.columna import (curva_interaccion, longitud_desarrollo_compresion,
                                                 momento_resistente, posiciones_barras, transferencia_base)
from geotecnia_nsr10.pilotes import (GrupoPilotes, Pilote, disenar_dado, disenar_pilote, resumen_puntal_tensor,
                                     revisar_puntal_tensor)
from geotecnia_nsr10.superficiales.diseno import Cargas, Columna, Materiales


def test_interaccion_seccion_cuadrada():
    # 0.40 x 0.40 m, f'c = 28 MPa, 4 #8 a 0.06 m de las caras, eje neutro c = 0.20 m (a = 0.17 m):
    # Cc = 0.85 x 28000 x 0.17 x 0.40 = 1618.4 kN; eps = +-0.0021 (fluyen): Cs = 1020 (420 - 23.8) = 404.1 kN,
    # T = 428.4 kN. Pn = 1594.1 kN; Mn = 1618.4 x 0.115 + (404.1 + 428.4) 0.14 = 302.7 kN·m;
    # et = 0.0021: phi = 0.65 + 0.25 x 0.0001/0.003 = 0.6583
    ys = posiciones_barras("cuadrada", 0.28, 4)
    assert sorted(ys) == pytest.approx([-0.14, -0.14, 0.14, 0.14])
    curva = curva_interaccion(0.40, "cuadrada", ys, 510, 28, 420)
    assert momento_resistente(curva, 0.6583 * 1594.1) == pytest.approx(0.6583 * 302.7, rel=0.005)
    # tracción pura 0.9 fy Ast y compresión máxima 0.75 x 0.65 [0.85 f'c (Ag - Ast) + fy Ast]
    assert curva[0] == pytest.approx((-0.9 * 420 * 2040 / 1000, 0))
    assert curva[-1][0] == pytest.approx(0.4875 * (0.85 * 28 * (160000 - 2040) + 420 * 2040) / 1000)
    assert momento_resistente(curva, 5000) == 0


def test_interaccion_seccion_circular():
    # con a = D/2 el bloque es medio círculo: área pi D²/8 y brazo 4R/(3 pi); sin acero, Mn = 0.85 f'c D³/12
    curva = curva_interaccion(0.5, "circular", [0.2, -0.2], 1e-6, 21, 420, puntos=4000)
    Pn, Mn = 850 * 21 * math.pi * 0.25 / 8, 850 * 21 * 0.5 ** 3 / 12
    c = 0.25 / 0.85
    phi = 0.65 + 0.25 * (max(0.003 * (0.45 - c) / c, 0.002) - 0.002) / 0.003
    tope = curva[-1][0]
    assert min(phi * Pn, tope) == pytest.approx(phi * Pn)
    assert momento_resistente(curva, phi * Pn) == pytest.approx(phi * Mn, rel=0.01)


def test_transferencia_en_la_base():
    # Columna de 0.40 m, f'c = 21: phi 0.85 f'c A1 = 0.65 x 17850 x 0.16 = 1856.4 kN; en la zapata de 2 m,
    # raíz(A2/A1) > 2 -> 3712.8 kN. Espigas 0.005 x 160000 = 800 mm² -> 8 #4 (ldc = 0.24 x 420/raíz(21) db = 0.279 m)
    t = transferencia_base(1500, 0.4, 0.4, 2, 2, 0.5, 0.40, 21, 420)
    assert t["phiPn_columna"] == pytest.approx(1856.4)
    assert t["phiPn_base"] == pytest.approx(3712.8)
    assert t["As"] == pytest.approx(800)
    assert (t["n"], t["barra"], t["cumple"]) == (8, "#4", True)
    assert t["ldc"] == pytest.approx(0.2793, abs=1e-3)
    assert longitud_desarrollo_compresion(0.0127, 50, 420) == pytest.approx(0.043 * 420 * 0.0127)
    # lo que pasa del aplastamiento va en acero: (2400 - 1856.4) / (0.65 x 420) = 1991 mm²
    assert transferencia_base(2400, 0.4, 0.4, 2, 2, 0.5, 0.40, 21, 420)["As"] == pytest.approx(1991, abs=1)
    assert not transferencia_base(1500, 0.4, 0.4, 2, 2, 0.3, 0.20, 21, 420)["cumple"]


def _dado(s=1.5, D=0.5, PD=1200, PL=600):
    return disenar_dado(GrupoPilotes(Pilote(D, 15), 2, 2, s), Columna(0.5, 0.5), Cargas(PD, PL), Materiales(fc=28))


def test_puntal_tensor():
    r = _dado()
    p = revisar_puntal_tensor(r)
    # R = (1.2 x 1200 + 1.6 x 600)/4 = 600 kN; T = 2 x 600 (0.75 - 0.125)/z en cada dirección
    z = 0.9 * r.d
    assert p["T"]["x"] == pytest.approx(1200 * 0.625 / z)
    assert p["As"]["y"] == pytest.approx(1200 * 0.625 / z * 1000 / (0.75 * 420))
    theta = math.atan(z / (0.625 * math.sqrt(2)))
    assert p["chequeos"][0]["valor"] == pytest.approx(math.degrees(theta))
    assert p["chequeos"][1]["valor"] == pytest.approx(600 / math.sin(theta))
    assert p["chequeos"][2]["limite"] == pytest.approx(0.75 * 0.85 * 28000 * 0.25)
    assert "Apéndice C-A" in resumen_puntal_tensor(p)


def test_punzonamiento_combinado():
    # fila de 4 pilotes juntos: las secciones de dos vecinos se traslapan y se revisan juntos
    g = GrupoPilotes(Pilote(0.3, 12), 4, 2, 0.75)
    r = disenar_dado(g, Columna(0.4, 0.4), Cargas(1600, 800), Materiales(fc=28), borde=0.6)
    assert g.s < math.sqrt(g.pilote.Ap) + r.d
    assert r.cumple and not any("combinado" in a for a in r.avisos)
    pp = r.punzonamiento_pilote
    assert pp["nombre"] == "los pilotes 1 y 5"
    assert pp["Vu"] == pytest.approx(2 * 400)  # (1.2 x 1600 + 1.6 x 800)/8 = 400 kN por pilote


def test_pilote_con_momento():
    filas = [{"D": 250.0, "L": 100.0}]
    sin = disenar_pilote(Pilote(0.5, 15), filas)
    con = disenar_pilote(Pilote(0.5, 15), filas, Mu=150, Vu=80)
    assert con.refuerzo["As_prov"] > sin.refuerzo["As_prov"]
    assert con.cumple and len(con.chequeos) == len(sin.chequeos) + 3
    for P, M in con.solicitaciones:
        assert momento_resistente(con.interaccion, P) >= M
    # Vc = 0.17 raíz(21) 0.5 x 0.4 = 155.8 kN; Vs = 2 x 70.9 x 420 x 0.4/0.075 = 317.6 kN, menor que su máximo
    cortante = con.chequeos[-1]
    assert cortante["limite"] == pytest.approx(0.75 * (155.8 + 317.6), rel=0.005)
    with pytest.raises(ValueError, match="aumente D"):
        disenar_pilote(Pilote(0.5, 15), filas, Mu=2000)

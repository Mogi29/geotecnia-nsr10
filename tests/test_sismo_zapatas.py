"""Zapata aislada con sismo: combinaciones de B.2.3 (suelo) y B.2.4 (concreto). Valores calculados a mano."""

import pytest

from geotecnia_nsr10.pilotes import GrupoPilotes, Pilote
from geotecnia_nsr10.pilotes.dado import disenar_dado
from geotecnia_nsr10.superficiales import (Cargas, Columna, Opciones, ParametrosSuelo, disenar_combinada, disenar_medianera,
                                           disenar_zapata, revisar_zapata)
from geotecnia_nsr10.superficiales.diseno import _integrar, _planos_ultimos, _solicitaciones

K = Columna(0.4, 0.4)


def test_combinaciones():
    c = Cargas(600, 300, MxD=-20, MxL=-10, PE=-100, MxE=150)
    s = c.sismo_suelo()
    assert s["D+0.7E"] == pytest.approx((670, -125, 0, 1))  # el momento de E se suma al de D
    assert s["D+0.75L-0.525E"] == pytest.approx((600 + 225 - 52.5, -20 - 7.5 - 78.75, 0, 1))
    assert s["0.6D-0.7E"] == pytest.approx((290, -117, 0, 0.6))
    u = c.sismo_ultimas()
    assert u["1.2D+1.0L+E"] == pytest.approx((1120, -184, 0, 1.2))
    assert u["0.9D-E"] == pytest.approx((440, -168, 0, 0.9))
    assert Cargas(600, 300).sismo_suelo() == {} and len(Cargas(600, 300, MyE=50).sismo_suelo()) == 3


def test_presion_sobre_el_suelo():
    # B = L = 2.05, peso = 20 x 1.5 x 2.05^2 = 126.075 kN; D-0.7E: N = 600 - 70 + 126.075 = 656.075 kN,
    # e = 105/656.075 = 0.16004 m < B/6 y q_max = 156.115 (1 + 6 x 0.16004/2.05) = 229.24 kPa
    r = revisar_zapata(Cargas(600, 300, PE=100, MxE=150), K, 2.05, 2.05, 0.45, ("#4", 13), ("#4", 13), q_adm=250)
    f = {x["combinacion"]: x for x in r.sismo["filas"]}
    assert f["D-0.7E"]["N"] == pytest.approx(656.075)
    assert f["D-0.7E"]["q_max"] == pytest.approx(229.24, abs=0.01) and f["D-0.7E"]["contacto"] == 1.0
    # D+0.75L+0.525E: N = 600 + 225 + 52.5 + 126.075 = 1003.575; M = 78.75; q = 238.80 + 6 M/B^3 = 293.65 > 250
    assert f["D+0.75L+0.525E"]["q_max"] == pytest.approx(1003.575 / 2.05 ** 2 + 6 * 78.75 / 2.05 ** 3)
    assert not f["D+0.75L+0.525E"]["cumple"] and not r.sismo["cumple"] and not r.cumple
    assert "D+0.75L+0.525E" in r.resumen() and "NO CUMPLE" in r.resumen()


def test_base_despegada_en_el_diseno_del_concreto():
    # 0.9D+E con Pu = 100 y Mux = 135.2 en una base de 2 x 2 m: w = 0.9 x 30 = 27 kPa, N = 100 + 108 = 208 kN,
    # e = 0.65 m, contacto = 3 (1 - 0.65) = 1.05 m: todo el voladizo de 0.8 m del lado despegado cuelga
    plano = _planos_ultimos(Cargas(100 / 0.9, 0, MxE=135.2), 2, 2, Opciones())["0.9D+E"][3]
    assert plano[3] == pytest.approx(27)
    # la presión neta equilibra la carga de la columna
    assert _integrar(plano, -1, 1, -1, 1, n=400) == pytest.approx(100, rel=1e-3)
    assert _integrar(plano, -1, 1, -1, 1, lambda x, y: x, n=400) == pytest.approx(135.2, rel=1e-3)
    s = _solicitaciones([(100, plano)], 2, 2, 0.4, 0.4, 0.4)
    assert s["ms"] == pytest.approx(27 * 0.8 ** 2 / 2)
    # lado cargado: triángulo de q_max = 2N/(3 L 0.35) = 198.10 kPa en 1.05 m, menos w:
    # a 0.8 m del borde q = 47.17; M = 2 [47.17 x 0.8^2/2 + (198.10 - 47.17) x 0.8^2/3 - 8.64] = 77.31 kN·m
    assert s["mx"] == pytest.approx(77.31, rel=1e-3)


def test_el_sismo_agranda_la_zapata():
    sin, con = (disenar_zapata(Cargas(600, 300, PE=100, MxE=m), K, q_adm=250) for m in (0, 250))
    assert con.B > sin.B and con.cumple and con.h >= sin.h
    assert any("sismo definió el tamaño" in a for a in con.avisos)
    rect = disenar_zapata(Cargas(900, 400, PE=50, MxE=200), K, q_adm=250, opciones=Opciones(relacion_LB=1.6))
    assert rect.L * 20 == pytest.approx(round(rect.L * 20))  # L en múltiplos de 5 cm
    menor = revisar_zapata(Cargas(600, 300, PE=100, MxE=250), K, con.B - 0.05, con.L - 0.05, con.h, ("#6", 20), ("#6", 20),
                           q_adm=250)
    assert not menor.sismo["cumple"]


def test_presion_admisible_con_sismo():
    c = Cargas(600, 300, PE=100, MxE=250)
    r = disenar_zapata(c, K, suelo=ParametrosSuelo(c=10, phi=28, gamma=18))
    assert r.sismo["q_adm"] == pytest.approx(r.geotecnia["qu"] / 1.5)  # Tabla H.4.7-1
    assert disenar_zapata(c, K, q_adm=250).sismo["q_adm"] == 250
    assert disenar_zapata(c, K, q_adm=250, opciones=Opciones(q_adm_sismo=375)).B < disenar_zapata(c, K, q_adm=250).B


def test_sismo_en_dos_direcciones():
    r = disenar_zapata(Cargas(600, 300, PE=100, MxE=150, MyE=150), K, q_adm=250)
    assert r.cumple and all(x["contacto"] >= 0.5 for x in r.sismo["filas"])


def test_casos_no_admitidos():
    with pytest.raises(ValueError, match="levanta la columna"):
        disenar_zapata(Cargas(600, 300, PE=600), K, q_adm=250)
    c = Cargas(300, 150, MxE=50)
    with pytest.raises(ValueError, match="sismo"):
        disenar_medianera(c, K, 200, separacion=(5, 5))
    with pytest.raises(ValueError, match="sismo"):
        disenar_combinada((Cargas(400, 200), c), (K, K), 4.5, 200)
    with pytest.raises(ValueError, match="sismo"):
        disenar_dado(GrupoPilotes(Pilote(0.5, 15), 2, 2, 1.5), K, c)

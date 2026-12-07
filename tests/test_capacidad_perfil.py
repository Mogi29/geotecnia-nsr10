"""Capacidad portante con perfil de suelo y nivel freático.

Caso base, calculado a mano: arena con c = 0, phi = 30°, gamma = 18 kN/m3,
gamma_sat = 20 kN/m3 (gamma' = 20 - 9.81 = 10.19), zapata cuadrada de
2 x 2 m con Df = 1 m.

Factores (los mismos validados en test_capacidad):
  Nq = 18.401, Ngamma = 22.402
  Fqs = 1 + tan 30° = 1.5774, Fgs = 1 - 0.4 = 0.6
  Fqd = 1 + 2 tan 30° (1 - sen 30°)^2 (Df/B) = 1.1443, Fgd = 1
  qu = q Nq Fqs Fqd + 0.5 gamma B Ngamma Fgs Fgd

Casos de nivel freático de Das ("Principios de ingeniería de
cimentaciones", modificación de las ecuaciones por nivel freático):
  Caso III, NF en z >= Df + B = 3 m:  q = 18,     gamma = 18      -> qu = 839.8 kPa
  Caso II,  NF en z = 2 m (d = 1 m):  q = 18,
            gamma = gamma' + (d/B)(gamma - gamma') = 14.095        -> qu = 787.3 kPa
  Caso I,   NF en z = 0.5 m:          q = 0.5(18) + 0.5(10.19) = 14.095,
            gamma = gamma' = 10.19                                  -> qu = 605.1 kPa
"""

from dataclasses import replace

import pytest

from geotecnia_nsr10.suelo import Estrato, PerfilSuelo
from geotecnia_nsr10.superficiales.capacidad import capacidad_estratificada
from geotecnia_nsr10.superficiales import (revisar_zapata, 
    Cargas, Columna, Opciones, ParametrosSuelo, capacidad_portante,
    capacidad_portante_perfil, disenar_zapata,
)


def arena(nivel_freatico, espesor=10.0):
    return PerfilSuelo([Estrato(espesor, gamma=18, gamma_sat=20, phi=30, nombre="Arena")],
                       nivel_freatico=nivel_freatico)


@pytest.mark.parametrize(
    "nf, q, gamma_eq, qu, caso",
    [
        (None, 18.0, 18.0, 839.8, "caso III"),
        (3.0, 18.0, 18.0, 839.8, "caso III"),
        (2.0, 18.0, 14.095, 787.3, "caso II"),
        (0.5, 14.095, 10.19, 605.1, "caso I"),
    ],
)
def test_casos_de_nivel_freatico(nf, q, gamma_eq, qu, caso):
    r = capacidad_portante_perfil(arena(nf), B=2, L=2, Df=1, FS=3)
    assert r["q"] == pytest.approx(q, abs=1e-3)
    assert r["gamma_eq"] == pytest.approx(gamma_eq, abs=1e-3)
    assert r["qu"] == pytest.approx(qu, abs=0.1)
    assert r["q_adm"] == pytest.approx(qu / 3, abs=0.05)
    assert caso in r["caso_nf"]
    assert r["avisos"] == []


def test_nf_profundo_coincide_con_suelo_homogeneo():
    # Sin nivel freático, el perfil de un solo estrato debe dar lo mismo
    # que la función original con ParametrosSuelo (incluida la cohesión).
    perfil = PerfilSuelo([Estrato(10, gamma=18, c=10, phi=28)])
    a = capacidad_portante_perfil(perfil, B=1.8, L=2.4, Df=1.2, FS=3)
    b = capacidad_portante(ParametrosSuelo(c=10, phi=28, gamma=18, FS=3), 1.8, 2.4, 1.2)
    assert a["qu"] == pytest.approx(b["qu"])


def test_arcilla_bajo_el_nivel_freatico():
    # phi = 0: Nq = 1 y Ngamma = 0, así que el nivel freático solo cambia q.
    # Relleno de 1 m (gamma 17) sobre arcilla (gamma_sat 19, c = 50), NF a 1 m.
    # q = 17*1 = 17 kPa; Nc = 5.14, Fcs = 1 + Nq/Nc = 1.1946, Fcd = 1 + 0.4*(1/2) = 1.2
    # qu = 50*5.14*1.1946*1.2 + 17 = 385.4 kPa
    perfil = PerfilSuelo([Estrato(1.0, gamma=17, nombre="Relleno"),
                          Estrato(9.0, gamma=18, gamma_sat=19, c=50, nombre="Arcilla")],
                         nivel_freatico=1.0)
    r = capacidad_portante_perfil(perfil, B=2, L=2, Df=1)
    assert r["estrato"] == "Arcilla"
    assert r["q"] == pytest.approx(17.0)
    assert r["qu"] == pytest.approx(385.4, abs=0.1)


def test_aviso_si_cambia_el_estrato_en_la_zona_de_falla():
    perfil = PerfilSuelo([Estrato(2.0, gamma=18, phi=30, nombre="Arena"),
                          Estrato(8.0, gamma=17, c=30, nombre="Arcilla blanda")])
    r = capacidad_portante_perfil(perfil, B=2, L=2, Df=1)
    assert r["estrato"] == "Arena"
    assert len(r["avisos"]) == 1 and "Meyerhof y Hanna" in r["avisos"][0]


def test_perfil_demasiado_corto():
    with pytest.raises(ValueError, match="Df \\+ B"):
        capacidad_portante_perfil(arena(None, espesor=2.5), B=2, L=2, Df=1)


def test_diseno_con_perfil():
    perfil = arena(2.0)
    r = disenar_zapata(Cargas(PD=600, PL=300), Columna(0.4, 0.4), perfil=perfil,
                       opciones=Opciones(Df=1.0))
    assert r.cumple
    assert "caso" in r.geotecnia["caso_nf"]
    # la presión admisible usada en planta es la del perfil para las dimensiones finales
    esperado = capacidad_portante_perfil(perfil, r.B, r.L, 1.0)["q_adm"]
    assert r.planta["q_adm"] == pytest.approx(esperado)
    assert "Nivel freático" in r.resumen()


def test_nivel_freatico_reduce_la_capacidad_y_aumenta_la_zapata():
    cargas, col = Cargas(PD=1200, PL=600), Columna(0.5, 0.5)
    seco = disenar_zapata(cargas, col, perfil=arena(None), opciones=Opciones(Df=1.0))
    alto = disenar_zapata(cargas, col, perfil=arena(0.5), opciones=Opciones(Df=1.0))
    assert alto.geotecnia["q_adm"] < seco.geotecnia["q_adm"]
    assert alto.B >= seco.B


def test_diseno_exige_una_sola_fuente_de_capacidad():
    with pytest.raises(ValueError):
        disenar_zapata(Cargas(600, 300), Columna(0.4, 0.4), q_adm=250, perfil=arena(None))
    with pytest.raises(ValueError):
        disenar_zapata(Cargas(600, 300), Columna(0.4, 0.4))


def test_meyerhof_hanna_das():
    # Das, ejemplo 4.5: arcilla de 120 kPa sobre una de 48 kPa a H = 1 m, B = 1 m, L = 1.5 m, Df = 1 m: 656.4 kPa
    # (el libro lee ca/c1 = 0.90 y la figura digitalizada da 0.904)
    x = capacidad_estratificada(PerfilSuelo([Estrato(2, 16.8, c=120), Estrato(10, 16.2, c=48)]), 1, 1.5, 1)
    assert x[0]["qu"] == pytest.approx(656.4, rel=0.003)
    # Das, ejemplo 4.4: arena de 40° sobre arcilla de 30 kPa, cimentación corrida: 282.6 kPa con Ks = 2.5 leído a ojo;
    # con el Ks digitalizado (2.85) da 154.2 + 107.4 x 2.85/2.5 + 21 = 297.4 kPa
    x = capacidad_estratificada(PerfilSuelo([Estrato(2.7, 17.5, phi=40), Estrato(10, 16.5, c=30)]), 2, 1e9, 1.2)
    assert x[0]["q2/q1"] == pytest.approx(0.081, abs=0.001)
    assert x[0]["qu"] == pytest.approx(154.2 + 107.4 * x[0]["Ks"] / 2.5 + 21, rel=0.002)
    assert x[0]["Ks"] == pytest.approx(2.85, abs=0.01)


def test_estrato_debil_lejos_no_influye():
    def qu(espesor):
        return capacidad_portante_perfil(PerfilSuelo([Estrato(espesor, 18, phi=32), Estrato(20, 17, c=25)]), 1, 1, 1)
    solo = capacidad_portante_perfil(PerfilSuelo([Estrato(30, 18, phi=32)]), 1, 1, 1)["qu"]
    assert qu(1.5)["qu"] < qu(2.5)["qu"] <= solo + 1e-9
    assert "estratificado" in qu(1.5)
    assert qu(10)["qu"] == pytest.approx(solo)


def test_estrato_debil_sobre_uno_firme():
    # Das, 8.ª edición, ejemplo 5.6: 4 x 6 pies a 3 pies en arcilla de 1200 lb/pie2, a H = 2 pies una de 2500:
    # qu = 9225 lb/pie2. El libro no usa factores de profundidad, toma 1 + 0.2 B/L como factor de forma y
    # gamma2 Df como sobrecarga de qb; aquí, a mano con los del módulo: Fcs = 1 + (4/6)/5.14 y Fcd = 1 + 0.4 (3/4)
    perfil = PerfilSuelo([Estrato(5, 0.110, c=1.2), Estrato(30, 0.125, c=2.5)])
    r = capacidad_portante_perfil(perfil, 4, 6, 3)
    f = 5.14 * (1 + 4 / 6 / 5.14) * 1.3
    assert r["qt"] == pytest.approx(1.2 * f + 0.33)
    assert r["qu"] == pytest.approx(r["qt"] + (2.5 * f + 0.33 - r["qt"]) * (1 - 2 / 4) ** 2)
    assert "más firme" in r["avisos"][0]
    # a más de B no influye, y justo en la base es la capacidad del de abajo
    lejos = capacidad_portante_perfil(PerfilSuelo([Estrato(7, 0.110, c=1.2), Estrato(30, 0.125, c=2.5)]), 4, 6, 3)
    assert lejos["qu"] == lejos["qt"]
    cerca = capacidad_portante_perfil(PerfilSuelo([Estrato(3 + 1e-7, 0.110, c=1.2), Estrato(30, 0.125, c=2.5)]), 4, 6, 3)
    assert cerca["qu"] == pytest.approx(2.5 * f + 0.33, rel=1e-5)
    # uno débil más abajo sigue limitando
    tres = capacidad_portante_perfil(PerfilSuelo([Estrato(5, 0.110, c=1.2), Estrato(1, 0.125, c=2.5),
                                                  Estrato(30, 0.11, c=0.2)]), 4, 6, 3)
    assert "estratificado" in tres and tres["qu"] < tres["qt"]


def test_zapata_agrandada_por_asentamiento():
    perfil = PerfilSuelo([Estrato(20, 18, phi=34, E=12000)])
    op = Opciones(Df=1.0, asentamiento_max=0.015)
    sin = disenar_zapata(Cargas(600, 300), Columna(0.4, 0.4), perfil=perfil, opciones=op)
    con = disenar_zapata(Cargas(600, 300), Columna(0.4, 0.4), perfil=perfil,
                         opciones=replace(op, ajustar_asentamiento=True))
    assert not sin.asentamientos["cumple"]
    assert con.asentamientos["cumple"] and con.cumple and con.B > sin.B
    assert any("asentamiento definió" in a for a in con.avisos)
    assert con.planta["q_max"] == pytest.approx(900 / (con.B * con.L))


def test_revisar_zapata():
    cargas, col = Cargas(600, 300), Columna(0.4, 0.4)
    d = disenar_zapata(cargas, col, q_adm=250)
    rx, ry = (d.refuerzo_x["barra"], d.refuerzo_x["n"]), (d.refuerzo_y["barra"], d.refuerzo_y["n"])
    r = revisar_zapata(cargas, col, d.B, d.L, d.h, rx, ry, q_adm=250)
    # la revisión del diseño da lo mismo que el diseño
    assert r.cumple
    assert r.refuerzo_x["s"] == pytest.approx(d.refuerzo_x["s"])
    assert r.flexion_x["As"] == pytest.approx(d.flexion_x["As"], rel=0.02)
    assert not revisar_zapata(cargas, col, d.B - 0.2, d.L - 0.2, d.h, rx, ry, q_adm=250).planta["cumple"]
    assert not revisar_zapata(cargas, col, d.B, d.L, d.h, (rx[0], 5), ry, q_adm=250).flexion_x["cumple"]
    assert not revisar_zapata(cargas, col, d.B, d.L, 0.30, rx, ry, q_adm=250).punzonamiento["cumple"]
    with pytest.raises(ValueError, match="no cabe"):
        revisar_zapata(cargas, col, 0.3, 1, 0.4, rx, ry, q_adm=250)

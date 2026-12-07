"""Zapatas medianeras, esquineras y combinadas, contra cálculos a mano por
equilibrio y contra las fórmulas de columna interior ya validadas."""

import pytest

from geotecnia_nsr10.estructural import concreto
from geotecnia_nsr10.superficiales import Cargas, Columna, Materiales, Opciones, disenar_combinada, disenar_medianera
from geotecnia_nsr10.superficiales.combinada import fuerzas_seccion
from geotecnia_nsr10.superficiales.medianeras import propiedades_seccion, punzonamiento_excentrico, viga_contrapeso

K = Columna(0.4, 0.4)


def test_punzonamiento_de_columna_interior_igual_a_la_formula_cerrada():
    d, B, Pu, Mu = 0.4, 3.0, 900.0, 60.0
    plano = (Pu / B ** 2, 12 * Mu / B ** 4, 0.0)
    p = punzonamiento_excentrico(Pu, Mu, 0, 0, 0, K, d, B, B, plano, 21)
    Vu = Pu * (1 - 0.8 ** 2 / 9)
    M = Mu - plano[1] * 0.8 ** 4 / 12  # menos el de la presión dentro de la sección
    assert p["lados"] == 4 and p["Vu"] == pytest.approx(Vu) and p["Mx"] == pytest.approx(M)
    assert p["vu"] == pytest.approx(concreto.esfuerzo_punzonamiento(Vu, M, 0, 0.4, 0.4, d)["vu"])


def test_seccion_de_borde_a_mano():
    # dos lados de 0.6 en x y uno de 0.8 en y, en x = 0.6: centroide (2*0.6*0.3 + 0.8*0.6)/2.0 = 0.42
    p = propiedades_seccion([(0, 0, 0.6, 0), (0, 0.8, 0.6, 0.8), (0.6, 0, 0.6, 0.8)], 0.4)
    J = 2 * (0.4 * 0.6 ** 3 / 12 + 0.6 * 0.4 ** 3 / 12 + 0.24 * 0.12 ** 2) + 0.8 * 0.4 * 0.18 ** 2
    assert (p["b0"], p["xg"], p["yg"], p["Jx"]) == pytest.approx((2.0, 0.42, 0.4, J))


def test_medianera_con_viga_en_equilibrio():
    r = disenar_medianera(Cargas(300, 150), K, 200, separacion=(5, 5))
    e = (r.B - 0.4) / 2
    dP = 450 * e / (5 - e)
    assert r.cumple and r.vigas["x"]["descarga"] == pytest.approx(dP)
    assert r.planta["q_max"] == pytest.approx((450 + dP) / (r.B * r.L)) and r.planta["q_max"] <= 170
    assert r.vigas["x"]["Mu"] == pytest.approx((1.2 * 300 + 1.6 * 150) * e)
    # flexión a lo ancho: voladizo con la presión última uniforme
    Ru = 600 * 5 / (5 - e)
    assert r.flexion_y["Mu"] == pytest.approx(Ru / r.L * ((r.L - 0.4) / 2) ** 2 / 2)
    assert r.flexion_x["Mu"] == pytest.approx(Ru / r.B * (r.B - 0.4) ** 2 / 2)


def test_esquinera_es_simetrica_y_con_dos_vigas():
    r = disenar_medianera(Cargas(200, 100), K, 200, "esquinera")
    assert r.punzonamiento["lados"] == 2 and r.cumple
    assert r.vigas["x"]["Mu"] == pytest.approx(r.vigas["y"]["Mu"])
    assert r.flexion_x["Mu"] == pytest.approx(r.flexion_y["Mu"])
    assert r.planta["R"] == pytest.approx(300 + 2 * r.vigas["x"]["descarga"])


def test_momento_de_la_columna_hacia_adentro_alivia_la_viga():
    sin, con = (disenar_medianera(Cargas(300, 150, MxD=m), K, 200) for m in (0, 60))
    e = (con.B - 0.4) / 2
    assert con.vigas["x"]["descarga"] == pytest.approx((450 * e - 60) / (5 - e))
    assert con.vigas["x"]["descarga"] < sin.vigas["x"]["descarga"]


def test_medianera_sin_viga():
    # contacto en 1.5 c1 y q_max = 2 P/(1.5 c1 L)
    r = disenar_medianera(Cargas(40, 20), K, 200, separacion=None, opciones=Opciones(relacion_LB=2))
    assert r.planta["contacto"] == pytest.approx(min(1, 0.6 / r.B))
    assert r.planta["q_max"] == pytest.approx(2 * 60 / (0.6 * r.L)) and r.cumple
    with pytest.raises(ValueError, match="viga de contrapeso"):
        disenar_medianera(Cargas(300, 150), K, 200, separacion=None)


def test_viga_de_contrapeso_a_mano():
    v = viga_contrapeso(400, 250, 0.4, 0.6, Materiales())
    d = 0.6 - 0.05 - 0.0095 - 0.0127
    assert v["d"] == pytest.approx(d)
    a = v["As"] * 420 / (0.85 * 21 * 400)  # mm
    assert 0.9 * v["As"] * 420 * (d * 1000 - a / 2) / 1e6 == pytest.approx(400, rel=1e-6)
    Vs = 250 / 0.75 - 0.17 * 21 ** 0.5 * 400 * d  # kN
    assert v["s"] <= min(142 * 420 * d / (Vs * 1000), d / 2) < v["s"] + 0.025
    assert not viga_contrapeso(2000, 250, 0.4, 0.6, Materiales())["cumple"]


def test_combinada_centrada_en_la_resultante():
    r = disenar_combinada((Cargas(400, 200), Cargas(600, 300)), (K, K), 4.5, 200)
    # resultante a 0.2 + 900*4.5/1500 = 2.9 m del borde: L = 5.8 m
    assert r.cumple and r.L == pytest.approx(5.8) and r.planta["e"] == pytest.approx(0, abs=1e-9)
    assert r.planta["q_max"] == pytest.approx(1500 / (5.8 * r.B))
    x, V, M = r.diagramas["1.2D+1.6L"]
    assert V[-1] == pytest.approx(0, abs=1e-6) and M[-1] == pytest.approx(0, abs=1e-6)
    # cortante cero entre columnas: w x = 800 -> x = 800/(2000/5.8) = 2.32 m; M = 800 (2.32/2 - 0.2) = 768
    assert r.superior["Mu"] == pytest.approx(768, rel=1e-3)
    # voladizo de la columna 2: 5.8 - 4.7 - 0.2 = 0.9 m
    assert r.inferior["Mu"] == pytest.approx(2000 / 5.8 * 0.9 ** 2 / 2)
    # sección crítica a d de la cara interior de la columna 2, en x = 4.5 - d
    assert r.cortante["Vu"] == pytest.approx(2000 / 5.8 * (4.5 - r.d) - 800)


def test_combinada_con_momentos_queda_en_equilibrio():
    r = disenar_combinada((Cargas(400, 200, MxD=40), Cargas(600, 300, MxL=-25)), (K, K), 4.5, 200)
    for _, V, M in r.diagramas.values():
        assert V[-1] == pytest.approx(0, abs=1e-6) and M[-1] == pytest.approx(0, abs=1e-6)


def test_combinada_con_la_columna_de_borde_mas_cargada():
    r = disenar_combinada((Cargas(500, 250), Cargas(300, 150)), (K, K), 4.5, 200)
    assert r.L == pytest.approx(4.9) and r.planta["q_max"] > r.planta["q_min"] > 0  # cubre las dos columnas
    with pytest.raises(ValueError, match="aumente a1"):
        disenar_combinada((Cargas(1000, 0), Cargas(100, 0)), (K, K), 4.5, 200)


@pytest.mark.parametrize("cambio", [dict(posicion="otra"), dict(separacion=(1.0, 1.0)), dict(q_adm=20)])
def test_datos_invalidos(cambio):
    with pytest.raises(ValueError):
        disenar_medianera(**{**dict(cargas=Cargas(300, 150), columna=K, q_adm=200), **cambio})


def test_sin_punzonamiento_si_la_seccion_sale_por_lados_opuestos():
    # columna de 0.4 con d = 0.8 en una base de 1.0 m de ancho: c + d = 1.2 m > 1.0 m
    z = punzonamiento_excentrico(800, 0, 0, 0, 0, K, 0.8, 5.0, 1.0, (160.0, 0.0, 0.0), 21)
    assert z["lados"] == 0 and z["cumple"]


def test_bowles_9_1_combinada():
    # cargas mayoradas con los factores del libro; L = 2 (0.15 + 2.948) = 6.196 m y B = 2.307 m
    L, B = 2 * (0.15 + (86.8 + 124 + 4.6 * 1366) / 2203), 2.307
    assert L == pytest.approx(6.196, abs=1e-3)
    args = ((837, 1366), (86.8, 124), (Columna(0.3, 0.3), Columna(0.38, 0.38)), (0.15 - L / 2, 4.75 - L / 2),
            (2203 / (L * B), 0, 0), L, B)
    # distancia al borde: cortante y momento de la salida del programa B-15
    for x, V, M in ((0.30, -730.33, -22.75), (1.0, -481.45, -446.87), (2.0, -125.89, -750.54),
                    (3.0, 229.66, -698.66), (4.56, 784.33, 92.26), (4.94, -446.56, 280.43)):
        assert fuerzas_seccion(x - L / 2, *args) == pytest.approx((V, M), abs=0.02)


def test_bowles_9_3_viga_de_contrapeso():
    op = Opciones(relacion_LB=0.7678)
    r = disenar_medianera(Cargas(890, 0), K, 183.6 + op.gamma_prom * op.Df, separacion=(6.2, 6.2), opciones=op)
    assert (r.B, r.L) == pytest.approx((2.80, 2.15))
    assert r.planta["R"] == pytest.approx(1103.6, abs=0.1)
    assert r.vigas["x"]["descarga"] == pytest.approx(213.6, abs=0.1)

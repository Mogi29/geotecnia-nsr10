"""Viga de amarre (A.3.6.4.2 y C.15.13). Valores calculados a mano."""

import pytest

from geotecnia_nsr10.superficiales import disenar_viga_amarre, texto_amarre


def test_viga_de_amarre():
    # F = 0.25 x 0.25 x 900 = 56.25 kN; As = 56250/(0.9 x 420) = 148.8 mm2; mínimo 0.01 x 300 x 300/2 = 450 mm2
    # -> 4 #4 = 516 mm2; phiTn = 0.9 x 420 x 516 = 195.0 kN
    # phiPn = 0.75 x 0.65 [0.85 x 21 (45000 - 516) + 420 x 516] = 492.8 kN
    r = disenar_viga_amarre(900, 0.25, 6.0, 0.30, 0.30)
    assert r["F"] == pytest.approx(56.25) and r["As_traccion"] == pytest.approx(148.8, abs=0.1)
    assert (r["n"], r["barra"], r["As"]) == (4, "#4", pytest.approx(450))
    assert r["phiTn"] == pytest.approx(195.0, abs=0.1) and r["phiPn"] == pytest.approx(492.8, abs=0.1)
    assert r["mayor_min"] == pytest.approx(0.20) and r["s_estribos"] == pytest.approx(0.15) and r["cumple"]
    assert texto_amarre(r).endswith("\nCUMPLE")


def test_dimensiones_minimas():
    # 6 m: DMI 6/40 = 0.15, DMO 6/30 = 0.20, DES 6/20 = 0.30 y además la menor >= 0.30
    assert disenar_viga_amarre(900, 0.25, 6.0, 0.25, 0.30, "DMO")["cumple"]
    r = disenar_viga_amarre(900, 0.25, 6.0, 0.25, 0.30, "DES")
    assert r["menor_min"] == pytest.approx(0.30) and not r["cumple"] and "NO CUMPLE" in texto_amarre(r)
    assert disenar_viga_amarre(900, 0.25, 12.0, 0.45, 0.60, "DES")["menor_min"] == pytest.approx(0.45)  # tope de 450 mm


def test_fuerza_grande():
    # F = 0.25 x 0.4 x 3000 + 100 = 400 kN -> As = 1058 mm2 > 450
    r = disenar_viga_amarre(3000, 0.40, 6.0, 0.30, 0.30, F_adicional=100)
    assert r["As"] == pytest.approx(1058.2, abs=0.1) and r["phiTn"] >= 400 and r["phiPn"] >= 400
    with pytest.raises(ValueError, match="aumente la sección"):  # 902.5 kN piden 2388 mm2, que no caben en 30 x 30
        disenar_viga_amarre(100, 0.10, 6.0, 0.30, 0.30, F_adicional=900)


def test_datos_invalidos():
    for cambio in ({"P": 0}, {"Aa": 0}, {"disipacion": "X"}, {"b": 0.20}, {"F_adicional": 1e5}):
        with pytest.raises(ValueError):
            disenar_viga_amarre(**{**dict(P=900, Aa=0.25, luz=6.0, b=0.30, h=0.30), **cambio})

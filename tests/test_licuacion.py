"""Pruebas del potencial de licuación con el SPT (Youd et al., 2001).

Los valores esperados se calcularon a mano con las ecuaciones del
encabezado de geotecnia_nsr10/licuacion/spt.py.
"""

import pytest

from geotecnia_nsr10.ensayos import SondeoSPT
from geotecnia_nsr10.licuacion import (correccion_finos, crr_75, deformaciones_licuacion, evaluar_licuacion,
                                       factor_k_sigma, factor_magnitud, factor_rd, idriss)
from geotecnia_nsr10.licuacion.deformaciones import deformacion
from geotecnia_nsr10.suelo import Estrato, PerfilSuelo


def perfil_arena(nf=2.0):
    return PerfilSuelo([Estrato(2, 18, phi=30, nombre="Arena seca"),
                        Estrato(28, 18, gamma_sat=19.5, phi=30, nombre="Arena saturada")],
                       nivel_freatico=nf)


def test_factores():
    assert factor_rd(6) == pytest.approx(1 - 0.00765 * 6)
    assert factor_rd(15) == pytest.approx(1.174 - 0.0267 * 15)
    assert factor_rd(25) == pytest.approx(0.744 - 0.008 * 25)
    assert factor_rd(35) == 0.5
    # CRR7.5 con (N1)60cs = 10: 1/24 + 10/135 + 50/145² - 1/200 = 0.11312
    assert crr_75(10) == pytest.approx(0.11312, abs=1e-5)
    assert crr_75(30) is None
    # MSF de Idriss vale 1 en Mw = 7.5 (es la magnitud de referencia)
    assert factor_magnitud(7.5) == pytest.approx(1.0, abs=1e-3)
    assert factor_magnitud(6.5) == pytest.approx(1.4419, abs=1e-4)
    # finos: FC <= 5 no cambia, FC >= 35 da 5 + 1.2 (N1)60
    assert correccion_finos(10, 3) == 10
    assert correccion_finos(10, 40) == pytest.approx(17)
    assert factor_k_sigma(80) == 1.0
    assert factor_k_sigma(200, f=0.7) == pytest.approx(2 ** -0.3)


def test_ensayo_calculado_a_mano():
    # z = 6 m, NF a 2 m: sigma = 2(18) + 4(19.5) = 114 kPa, u = 4(9.81) = 39.24, sigma' = 74.76 kPa
    # rd = 1 - 0.00765(6) = 0.9541; CSR = 0.65(0.25)(114/74.76)(0.9541) = 0.23642
    # N = 12 con barras de 7 m (eta_R = 0.95): N60 = 11.4; CN = (100/74.76)^0.5 = 1.1566; (N1)60 = 13.185
    # FC = 15 %: alfa = exp(1.76 - 190/225) = 2.4981, beta = 0.99 + 15^1.5/1000 = 1.0481
    # (N1)60cs = 2.4981 + 1.0481(13.185) = 16.317; CRR7.5 = 0.17357
    # Mw = 7.5: MSF = 0.99964; Ksigma = 1 (sigma' < 100 kPa); FS = 0.17357(0.99964)/0.23642 = 0.7339
    sondeo = SondeoSPT(perfil_arena(), [(6.0, 12)])
    r = evaluar_licuacion(sondeo, amax=0.25, Mw=7.5, finos=15)
    f = r.filas[0]
    assert f["CSR"] == pytest.approx(0.23642, abs=1e-5)
    assert f["N1_60"] == pytest.approx(13.185, abs=1e-3)
    assert f["N1_60cs"] == pytest.approx(16.317, abs=1e-3)
    assert f["CRR75"] == pytest.approx(0.17357, abs=1e-5)
    assert f["FS"] == pytest.approx(0.7339, abs=1e-4)
    assert f["estado"] == "licúa"
    assert not r.cumple
    # con Mw = 6.5: MSF = 1.4419, FS = 0.17357(1.4419)/0.23642 = 1.0586
    assert evaluar_licuacion(sondeo, 0.25, 6.5, 15).filas[0]["FS"] == pytest.approx(1.0586, abs=1e-4)
    assert "LICÚA" in r.resumen()


def test_estados_sin_calculo():
    perfil = PerfilSuelo([Estrato(2, 18, phi=30), Estrato(3, 17, gamma_sat=18, c=40),
                          Estrato(25, 18, gamma_sat=19.5, phi=30)], nivel_freatico=2)
    sondeo = SondeoSPT(perfil, [(1.5, 10), (3.5, 8), (10, 45)])
    r = evaluar_licuacion(sondeo, amax=0.25)
    estados = [f["estado"] for f in r.filas]
    assert estados[0] == "sobre el nivel freático"
    assert estados[1].startswith("suelo cohesivo")
    assert estados[2].startswith("denso")  # NSR-10 H.10.2.2.2 c: (N1)60 >= 30
    assert all(f["FS"] is None for f in r.filas)
    assert r.cumple


def test_nivel_freatico_profundo_y_errores():
    r = evaluar_licuacion(SondeoSPT(perfil_arena(nf=None), [(5, 10)]), amax=0.3)
    assert any("H.10.2.2.2" in a for a in r.avisos)
    sondeo = SondeoSPT(perfil_arena(), [(5, 10), (8, 12)])
    with pytest.raises(ValueError, match="finos"):
        evaluar_licuacion(sondeo, 0.25, finos=[10])
    with pytest.raises(ValueError, match="amax"):
        evaluar_licuacion(sondeo, 0)
    with pytest.raises(ValueError, match="Mw"):
        evaluar_licuacion(sondeo, 0.25, Mw=10)


# ---------------------------------------------------------------- con el CPT (Robertson y Wride, 1998)

def test_factor_kc_y_crr_cpt():
    from geotecnia_nsr10.licuacion import crr_75_cpt, factor_kc
    # Kc(2.0) = -0.403*16 + 5.581*8 - 21.63*4 + 33.75*2 - 17.88 = 1.300
    assert factor_kc(1.5) == 1.0
    assert factor_kc(2.0) == pytest.approx(1.300, abs=1e-3)
    # CRR7.5: Qtn,cs = 100 -> 93 * 0.1^3 + 0.08 = 0.173; Qtn,cs = 40 -> 0.833 * 0.04 + 0.05 = 0.08332
    assert crr_75_cpt(100) == pytest.approx(0.173)
    assert crr_75_cpt(40) == pytest.approx(0.08332)


def test_licuacion_cpt_arena_limpia():
    from geotecnia_nsr10.ensayos import SondeoCPT
    from geotecnia_nsr10.licuacion import crr_75_cpt, evaluar_licuacion_cpt
    # NF a 2 m, gamma = 18 / gamma_sat = 20, z = 6: sigma = 116, sigma' = 116 - 39.24 = 76.76 kPa
    # rd = 1 - 0.00765*6 = 0.9541; CSR = 0.65 * 0.25 * 116 / 76.76 * 0.9541 = 0.2343; MSF(7.5) ~ 1, Ks = 1
    perfil = PerfilSuelo([Estrato(15, 18, gamma_sat=20, phi=32)], nivel_freatico=2)
    sondeo = SondeoCPT(perfil, [(1.0, 5000, 30), (6.0, 9000, 25), (8.0, 1500, 60)])
    r = evaluar_licuacion_cpt(sondeo, amax=0.25, Mw=7.5)
    seca, arena, fina = r.filas
    assert seca["estado"] == "sobre el nivel freático"
    assert arena["Ic"] <= 1.64 and arena["Kc"] == 1.0
    assert arena["CSR"] == pytest.approx(0.2343, abs=1e-4)
    assert arena["FS"] == pytest.approx(crr_75_cpt(arena["Qtn"]) * r.MSF / arena["CSR"])
    assert fina["Ic"] > 2.6 and fina["FS"] is None
    assert "LICÚA" in r.resumen() or "NO HAY" in r.resumen()


def test_factores_idriss_boulanger():
    # Cálculo a mano con las ecuaciones del encabezado de idriss.py:
    # z = 10 m, Mw = 7.5: a = -0.6817, b = 0.07627 -> rd = exp(-0.1097) = 0.896
    assert idriss.rd_ib(10, 7.5) == pytest.approx(0.896, abs=1e-3)
    # N = 15: exponente 1.0638 + 0.0142 - 0.2568 + 0.1216 - 2.8 = -1.8571
    assert idriss.crr_75_ib(15) == pytest.approx(0.1561, abs=1e-4)
    assert idriss.crr_75_ib(38) is None
    assert idriss.msf_ib(7.5) == pytest.approx(1.0, abs=1e-3)
    # FC = 35 %: exp(1.63 + 0.2771 - 0.2011) = 5.51; con 5 % la corrección es despreciable
    assert idriss.delta_finos_ib(35) == pytest.approx(5.51, abs=0.01)
    assert idriss.delta_finos_ib(5) < 0.01
    # a una atmósfera CN y Ksigma valen 1
    assert idriss.n1_60cs_ib(12, 101.325, 0)[0] == pytest.approx(12, rel=0.02)
    assert idriss.k_sigma_ib(101.325, 15) == pytest.approx(1.0, abs=0.01)


def test_metodo_idriss_en_el_sondeo():
    s = SondeoSPT(perfil_arena(), [(6, 12)])
    y, i = (evaluar_licuacion(s, 0.25, 7.5, [5], metodo=m) for m in ("youd", "idriss"))
    f = i.filas[0]
    assert f["FS"] == pytest.approx(f["CRR75"] * i.MSF * f["Ksigma"] / f["CSR"])
    # los dos métodos dan resultados parecidos con arena limpia y Mw = 7.5
    assert f["FS"] == pytest.approx(y.filas[0]["FS"], rel=0.15)
    assert "Idriss y Boulanger" in i.resumen()
    with pytest.raises(ValueError, match="metodo"):
        evaluar_licuacion(s, 0.25, 7.5, metodo="otro")


def test_deformaciones():
    # Dr = 0.5, FS = 1.5: gamma_lim = 0.4015, F_alfa = 0.882,
    # gamma = 0.035 x 0.5 x 0.118 / 0.618 = 0.003341; eps_v = 1.5 exp(-1.25) x 0.003341 = 0.001436
    assert deformacion(0.5, 1.5) == pytest.approx((0.003341, 0.001436), rel=1e-3)
    # con FS = 1 la ecuación da gamma = 0.035 para cualquier densidad
    assert deformacion(0.7, 1.0)[0] == pytest.approx(0.035)
    assert deformacion(0.5, 2.0) == (0.0, 0.0)
    assert deformacion(0.5, 0.5)[0] == pytest.approx(0.4015, abs=1e-4)


def test_asentamiento_y_corrimiento():
    r = evaluar_licuacion(SondeoSPT(perfil_arena(), [(1.5, 10), (3, 10), (5, 10), (7, 10)]), 0.35, 7.5)
    x = deformaciones_licuacion(r, 2.0, pendiente=1.0)
    # franjas: de 2.25 (mitad entre 1.5 y 3) a 4, de 4 a 6 y de 6 a 8
    assert [f["dz"] for f in x["filas"]] == pytest.approx([1.75, 2, 2])
    assert x["asentamiento"] == pytest.approx(sum(f["eps_v"] * f["dz"] for f in x["filas"]))
    assert 0.1 < x["asentamiento"] < 0.3
    assert x["LD"] == pytest.approx(1.2 * x["LDI"])
    # cara libre con L/H = 10: 6 x 10^-0.8 = 0.951
    assert deformaciones_licuacion(r, 2.0, cara_libre=(40, 4))["LD"] == pytest.approx(0.951 * x["LDI"], rel=1e-3)
    for malo in ({"pendiente": 5}, {"cara_libre": (10, 5)}):
        with pytest.raises(ValueError):
            deformaciones_licuacion(r, 2.0, **malo)

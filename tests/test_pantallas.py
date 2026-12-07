"""Pruebas de las tablestacas en arena (Das, Principles of Foundation Engineering, edición SI, cap. 9).

El libro trabaja con Ka y Kp redondeados (0.307 y 3.25 en el 9.1) y redondea L4 al resolver por tanteo:
- Ejemplo 9.1: escribe L4 ≈ 4.8 m, pero su propia cuártica L4^4 + 7.66 L4^3 - 16.65 L4^2 - 151.93 L4
  - 230.72 = 0 tiene la raíz 4.747 m; con los coeficientes sin redondear la raíz es 4.742 m.
- Ejemplo 9.5: escribe L4 = 2.7 m; su cúbica da 2.682 m. Con ese valor F = 209.07 - 0.5(9.69)(2.667)(2.682²)
  = 116.13 kN/m (el libro da 114.87 ≈ 115) y, con su Ec. 9.69, Mmax = 351.97 kN·m/m (el libro da 344.9).
"""

import math

import pytest

from geotecnia_nsr10.pantallas import Tablestaca, analizar_tablestaca


def test_das_9_1_voladizo_en_arena():
    r = analizar_tablestaca(Tablestaca(2, 3, 15.9, 32, 19.33, sigma_adm=172e3))
    assert r.sigma1 == pytest.approx(9.763, abs=0.02)
    assert r.sigma2 == pytest.approx(18.53, abs=0.03)
    assert r.L3 == pytest.approx(0.66, abs=0.005)
    assert r.P == pytest.approx(58.32, abs=0.1)
    assert r.z_barra == pytest.approx(2.23, abs=0.005)
    assert r.L4 == pytest.approx(4.747, abs=0.01)  # libro: ≈ 4.8 por tanteo
    assert r.D_teorica == pytest.approx(0.66 + 4.747, abs=0.015)
    assert r.longitud == pytest.approx(2 + 3 + 1.3 * r.D_teorica)
    # Mmax = 209.39 kN·m/m y S = 1.217e-3 m3/m (libro)
    assert r.M_max == pytest.approx(209.39, rel=0.003)
    assert r.S_requerido == pytest.approx(1.217e-3, rel=0.003)
    # equilibrio del diagrama completo: la suma de fuerzas horizontales es nula
    d = r.diagrama
    assert abs(sum((z2 - z1) * (p1 + p2) / 2 for (z1, p1), (z2, p2) in zip(d, d[1:]))) < 1e-6 * r.P


def test_das_9_5_anclada_soporte_libre():
    r = analizar_tablestaca(Tablestaca(3.05, 6.1, 16, 30, 19.5, ancla=1.53))
    assert r.sigma1 == pytest.approx(16.27, abs=0.01)
    assert r.sigma2 == pytest.approx(35.97, abs=0.01)
    assert r.L3 == pytest.approx(1.39, abs=0.005)
    assert r.P == pytest.approx(209.07, rel=0.001)
    assert r.z_barra == pytest.approx(4.21, abs=0.005)
    assert r.L4 == pytest.approx(2.682, abs=0.003)  # libro: 2.7
    assert r.F_ancla == pytest.approx(116.13, rel=0.002)  # libro: 114.87 con L4 = 2.7
    assert r.M_max == pytest.approx(351.97, rel=0.003)  # libro: 344.9 con F = 115
    assert r.z_M_max == pytest.approx(3.05 + 4.014, abs=0.02)
    # equilibrio: el área del diagrama neto es igual a la fuerza del ancla
    d = r.diagrama
    area = sum((z2 - z1) * (p1 + p2) / 2 for (z1, p1), (z2, p2) in zip(d, d[1:]))
    assert area == pytest.approx(r.F_ancla, rel=1e-9)


def test_sin_nivel_freatico_y_fs_sobre_kp():
    # sin agua: gamma en todo y L2 = 0; con FS sobre Kp la pantalla es más larga
    seca = analizar_tablestaca(Tablestaca(5, 0, 18, 30, nivel_freatico=False))
    assert seca.sigma2 == pytest.approx(18 * 5 / 3)
    assert seca.L3 == pytest.approx(30 / (18 * (3 - 1 / 3)))
    fs = analizar_tablestaca(Tablestaca(5, 0, 18, 30, nivel_freatico=False, FS_Kp=1.5))
    assert fs.D_teorica > seca.D_teorica


def test_datos_invalidos():
    with pytest.raises(ValueError):
        Tablestaca(2, 3, 18, 30)  # con nivel freático falta gamma_sat
    with pytest.raises(ValueError):
        Tablestaca(2, 3, 18, 30, nivel_freatico=False)  # sin agua, L2 debe ser 0
    with pytest.raises(ValueError):
        Tablestaca(2, 3, 18, 30, 20, ancla=3)  # ancla bajo el nivel freático
    with pytest.raises(ValueError):
        analizar_tablestaca(Tablestaca(2, 3, 18, 10, 20, FS_Kp=3.0))  # Kp/FS < Ka


def test_estabilidad_general_bajo_la_punta():
    from geotecnia_nsr10.pantallas import estabilidad_general
    from geotecnia_nsr10.suelo import Estrato, PerfilSuelo
    from geotecnia_nsr10.taludes import Talud, fs_bishop
    r = analizar_tablestaca(Tablestaca(5, 0, 18, 32, nivel_freatico=False))
    g = estabilidad_general(r)
    c = g["circulo"]
    assert c.base(0.0) <= -r.D + 1e-9  # no corta la pantalla
    # es un corte vertical en el mismo suelo: mismo FS con el módulo de taludes
    corte = Talud(5, 90, PerfilSuelo([Estrato(60, 18, phi=32)]))
    assert fs_bishop(corte, c) == pytest.approx(g["FS"], rel=1e-9)


def test_sifonamiento_a_mano():
    from geotecnia_nsr10.pantallas import sifonamiento
    s = sifonamiento(3.0, 2.0, 19.62)
    assert s["i"] == pytest.approx(3 / (math.pi * 2)) and s["i_critico"] == pytest.approx(1.0)
    assert s["FS"] == pytest.approx(2 * math.pi / 3)


def test_tirante_a_mano():
    from geotecnia_nsr10.pantallas import disenar_tirante
    # horizontal a 2 m en arena seca: sigma'v = 36 kPa constante, K0 = 0.5, phi = 30°
    r = analizar_tablestaca(Tablestaca(6, 0, 18, 30, ancla=2.0, nivel_freatico=False))
    t = disenar_tirante(r, 2.0, inclinacion=0, diametro=0.2, FS=2)
    T = r.F_ancla * 2
    assert t["T"] == pytest.approx(T)
    assert t["bulbo"] == pytest.approx(2 * T / (math.pi * 0.2 * 36 * 0.5 * math.tan(math.radians(30))))
    assert t["libre"] == pytest.approx((6 + r.L3 - 2) * math.tan(math.radians(30)) + 1.5)
    assert t["As"] == pytest.approx(T * 1000 / (0.6 * 1860))
    with pytest.raises(ValueError, match="no tiene ancla"):
        disenar_tirante(analizar_tablestaca(Tablestaca(5, 0, 18, 32, nivel_freatico=False)), 2)


def test_das_14_4_y_14_6_voladizo_en_arcilla():
    # Das, 8.ª edición, ejemplo 14.4: D = 2.13 m, L4 = 1.17 m, Mmax = 103.59 kN·m/m, S = 0.6e-3 m3/m
    r = analizar_tablestaca(Tablestaca(2, 3, 15.9, 32, 19.33, c=47, aumento=0.5, sigma_adm=172.5e3))
    assert r.P == pytest.approx(52.2, abs=0.1) and r.z_barra == pytest.approx(1.78, abs=0.005)
    assert r.D == pytest.approx(1.5 * 2.13, abs=0.01)
    (z5, n), (punta, m) = r.diagrama[-2:]
    assert punta - z5 == pytest.approx(1.17, abs=0.005)
    assert n == pytest.approx(-127.64, abs=0.01) and m == pytest.approx(248.36, abs=0.01)
    assert r.M_max == pytest.approx(103.59, rel=0.002) and r.S_requerido == pytest.approx(0.6e-3, rel=0.005)
    # ejemplo 14.6, sin agua: 284 D² - 192 D - 797.5 = 0 (el libro escribe D ≈ 2.1) y Mmax = 208.23
    r = analizar_tablestaca(Tablestaca(6, 0, 16, 30, nivel_freatico=False, c=95))
    assert r.D_teorica == pytest.approx((192 + math.sqrt(192 ** 2 + 4 * 284 * 797.5)) / 568, rel=1e-4)
    assert r.M_max == pytest.approx(208.23, rel=0.001)
    with pytest.raises(ValueError, match="muy blanda"):
        Tablestaca(6, 0, 16, 30, nivel_freatico=False, c=24)


def test_das_14_11_anclada_en_arcilla():
    # D² + 15 D - 25.43 = 0: la raíz es 1.54 m. El libro escribe 1.6, y con ese valor F = 70.38 kN/m
    r = analizar_tablestaca(Tablestaca(3, 6, 17, 35, 20, c=41, ancla=1.5))
    assert r.P == pytest.approx(153.36, abs=0.05) and r.z_barra == pytest.approx(3.2, abs=0.02)
    assert r.D_teorica == pytest.approx(1.54, abs=0.01)
    assert r.F_ancla == pytest.approx(153.36 - 51.86 * r.D_teorica, abs=0.05)
    # el Mmax del ejemplo 14.12 (225.66) tiene un error de cuentas; a mano, con el cortante nulo a x bajo el agua
    F, x = r.F_ancla, r.z_M_max - 3
    assert 20.73 - F + 13.82 * x + 1.381 * x ** 2 == pytest.approx(0, abs=0.1)
    assert r.M_max == pytest.approx(F * (x + 1.5) - 20.73 * (x + 1) - 13.82 * x ** 2 / 2 - 1.381 * x ** 3 / 3, rel=1e-3)


def test_rowe_contra_los_ejemplos_de_das():
    from dataclasses import replace
    from geotecnia_nsr10.pantallas import reduccion_rowe
    from geotecnia_nsr10.pantallas.verificaciones import ROWE_ARCILLA
    # ejemplo 14.9: H' = 14.48 m, Mmax = 344.9; PZ-22 (log rho = -2.7, Md/Mmax = 0.495) no sirve en arena
    # suelta y PZ-27 (-3.04, 0.834) sí
    r = replace(analizar_tablestaca(Tablestaca(3.05, 6.1, 16, 30, 19.5, ancla=1.53)), longitud=14.48, M_max=344.9)
    pz22, pz27 = reduccion_rowe(r, 116.2e-6), reduccion_rowe(r, 255.9e-6)
    assert pz22["log_rho"] == pytest.approx(-2.7, abs=0.005) and pz27["log_rho"] == pytest.approx(-3.04, abs=0.005)
    assert 0.495 < pz22["factor"] and pz27["factor"] < 0.834
    assert reduccion_rowe(r, 255.9e-6, densidad="densa")["factor"] < pz27["factor"]
    assert reduccion_rowe(r, 1.0)["factor"] == 1.0  # muy rígida: sin reducción
    # ejemplo 14.12: H' = 11.8 m (Sn = 0.457, alfa = 0.763); el libro lee 0.9 para las tres flexibilidades
    r = replace(analizar_tablestaca(Tablestaca(3, 6, 17, 35, 20, c=41, ancla=1.5)), longitud=11.8)
    for log_rho in ROWE_ARCILLA:
        I = 10.91e-7 * 11.8 ** 4 / 207000 / 10 ** (log_rho + 1e-9)
        assert reduccion_rowe(r, I)["factor"] == pytest.approx(0.9, abs=0.025)
    with pytest.raises(ValueError, match="ancladas"):
        reduccion_rowe(analizar_tablestaca(Tablestaca(2, 3, 15.9, 32, 19.33)), 1e-4)


def test_diferencia_de_agua():
    from geotecnia_nsr10.pantallas import estabilidad_general
    ka, kp, gw, g = 1 / 3, 3.0, 9.81, 20 - 9.81
    r = analizar_tablestaca(Tablestaca(1, 4, 18, 30, 20, ancla=0.5, h_agua=4))
    D = r.D_teorica
    i = 4 / (4 + 2 * D)
    # a mano en la punta: el agua tiene la misma presión a los dos lados
    assert gw * (1 - i) * (4 + D) == pytest.approx(gw * (1 + i) * D)
    assert r.diagrama[-1][1] == pytest.approx(ka * (18 + (g + i * gw) * (4 + D)) - kp * (g - i * gw) * D)
    # a nivel del fondo: activa con el peso aumentado por el flujo, más el agua
    assert r.sigma2 == pytest.approx(ka * (18 + (g + i * gw) * 4) + gw * (1 - i) * 4)
    base = analizar_tablestaca(Tablestaca(1, 4, 18, 30, 20, ancla=0.5))
    assert r.D > base.D and r.M_max > base.M_max and r.F_ancla > base.F_ancla
    # arcilla: el agua se suma completa hasta el fondo y a la carga a ese nivel
    a = analizar_tablestaca(Tablestaca(1, 4, 18, 30, 20, ancla=0.5, h_agua=4, c=50))
    assert a.sigma2 == pytest.approx(ka * (18 + g * 4) + gw * 4)
    assert a.diagrama[-1][1] == pytest.approx(18 + g * 4 + gw * 4 - 200)
    # la estabilidad general baja con la diferencia de agua, para la misma profundidad
    r.datos.h_agua = 0.0
    sin = estabilidad_general(r)["FS"]
    r.datos.h_agua = 4.0
    assert estabilidad_general(r)["FS"] < sin
    with pytest.raises(ValueError, match="diferencia de nivel"):
        Tablestaca(1, 4, 18, 30, 20, h_agua=5)


def test_caquot_kerisel():
    from geotecnia_nsr10.empujes import kp_caquot_kerisel, kp_rankine
    # tablas de la ayuda de GEO5: phi = 30, Kp = 6.42 con delta = phi y psi = 0.811 con delta/phi = 0.6
    assert kp_caquot_kerisel(30, 30) == pytest.approx(6.42)
    assert kp_caquot_kerisel(30, 18) == pytest.approx(6.42 * 0.811)
    for phi in (5, 12, 28, 33, 42):  # pantalla lisa: Rankine
        assert kp_caquot_kerisel(phi) == pytest.approx(kp_rankine(phi), rel=0.005)
    with pytest.raises(ValueError):
        kp_caquot_kerisel(46)


def _pantalla(c1, phi1, c2, phi2, nf=1.5, **k):
    from geotecnia_nsr10.pantallas import PantallaEstratificada, analizar_pantalla
    from geotecnia_nsr10.suelo import Estrato, PerfilSuelo
    perfil = PerfilSuelo([Estrato(7, 18.8, 18.8, c1, phi1), Estrato(40, 19.2, 19.2, c2, phi2)], nf)
    return analizar_pantalla(PantallaEstratificada(perfil, 7, 1, **k))


def test_estratificada_igual_a_das_en_arena_seca():
    from geotecnia_nsr10.pantallas import PantallaEstratificada, analizar_pantalla
    from geotecnia_nsr10.suelo import Estrato, PerfilSuelo
    das = analizar_tablestaca(Tablestaca(6, 0, 18, 30, ancla=1.5, nivel_freatico=False))
    r = analizar_pantalla(PantallaEstratificada(PerfilSuelo([Estrato(30, 18, phi=30)]), 6, 1.5))
    assert r.D_teorica == pytest.approx(das.D_teorica, rel=0.002)
    assert r.F_ancla == pytest.approx(das.F_ancla, rel=0.002) and r.M_max == pytest.approx(das.M_max, rel=0.002)


def test_estratificada_sin_friccion_a_mano():
    # phi = 0, esfuerzos totales. Detrás no hay presión hasta z0 = 2 cu k / gamma (k = raíz(1 + a/cu)) y delante
    # la neta bajo el fondo es constante porque la activa de la arcilla rígida es nula: -2 c k2 - gamma2 y
    r = _pantalla(25, 0, 100, 0, k_min=0.0, adhesiones=(24, 45))
    k1, k2 = math.sqrt(1.96), math.sqrt(1.45)
    z0 = 2 * 25 * k1 / 18.8
    P = 18.8 * (7 - z0) ** 2 / 2
    brazo = 7 - (7 - z0) / 3 - 1
    D = r.D_teorica
    assert 200 * k2 * D * (6 + D / 2) + 19.2 * D ** 2 * (3 + D / 3) == pytest.approx(P * brazo, rel=1e-4)
    assert r.F_ancla == pytest.approx(P - 200 * k2 * D - 19.2 * D ** 2 / 2, rel=1e-4)


def test_estratificada_drenada_a_mano():
    # problema 15.15 de Budhu con c' = 25 y 100 kPa, sin presión mínima: estratos, terreno a 15° y agua a 1.5 m
    from geotecnia_nsr10.empujes import ka_coulomb
    r = _pantalla(25, 30, 100, 28, beta=15, k_min=0.0)
    f, b = math.radians(30), math.radians(15)
    ka, kac = ka_coulomb(30, alpha=15), math.cos(f) * math.cos(b) / (1 + math.sin(f - b))
    g, gw = 18.8 - 9.81, 9.81
    suelo = max(ka * (18.8 * 1.5 + g * 5.5) - 50 * kac, 0)  # en z = 7
    assert r.datos.presiones(7 - 1e-9)[0] == pytest.approx(suelo + gw * 5.5, rel=1e-6)
    assert r.datos.presiones(7.0)[0] == pytest.approx(gw * 5.5)  # la cohesión anula la activa de la arcilla rígida
    kp = r.datos.coeficientes[1]["Kp"]
    assert r.datos.presiones(8.0)[1] == pytest.approx(kp * (19.2 - gw) + 200 * math.sqrt(kp) + gw)
    # equilibrio con el diagrama: la fuerza es el agua y el suelo menos el pasivo, y el momento en el ancla es nulo
    zs = [z for z, *_ in r.diagrama]
    dz = [(zs[i + 1] - zs[i - 1]) / 2 for i in range(1, len(zs) - 1)]
    neto = [(z, a - p) for z, a, p in r.diagrama[1:-1]]
    assert sum(q * h for (_, q), h in zip(neto, dz)) == pytest.approx(r.F_ancla, rel=0.02)
    assert abs(sum(q * h * (z - 1) for (z, q), h in zip(neto, dz))) < 0.02 * r.F_ancla * 6
    # la presión mínima, el FS del pasivo y quitar la cohesión piden más pantalla
    assert r.D < _pantalla(25, 30, 100, 28, beta=15).D < _pantalla(25, 30, 100, 28, beta=15, FS_pasivo=1.5).D
    assert _pantalla(0, 30, 0, 28, beta=15).D > 10


def test_ancla_y_concreto_a_mano():
    from geotecnia_nsr10.pantallas import disenar_concreto, revisar_ancla
    r = _pantalla(0, 30, 0, 30, nf=None)
    a = revisar_ancla(r, 2.5, 8, 4, 24, 0.15, 0)
    assert a["T"] == pytest.approx(2.5 * r.F_ancla)
    assert a["FS"] == pytest.approx(math.pi * 0.15 * 4 * 24 / a["T"])
    # sin terreno inclinado la cuña es la de Rankine, a 45 + phi/2, desde el punto de presión neta nula
    y = 18.8 * 7 / 3 / (19.2 * (3 - 1 / 3))
    assert a["libre_min"] == pytest.approx((6 + y) * math.tan(math.radians(30)) + 1.5, abs=0.03)
    k = disenar_concreto(r, 0.6)
    assert k["Mu"] == pytest.approx(1.6 * r.M_max) and k["Vu"] == pytest.approx(1.6 * r.V_max)


def test_estabilidad_general_de_la_estratificada():
    from geotecnia_nsr10.pantallas import estabilidad_pantalla
    from geotecnia_nsr10.suelo import PerfilSuelo
    from geotecnia_nsr10.taludes import Talud, fs_bishop
    plano = _pantalla(25, 30, 100, 28, nf=None)
    g = estabilidad_pantalla(plano)
    assert g["circulo"].base(0.0) <= -plano.D + 1e-9
    # terreno horizontal y sin agua: el mismo FS del corte vertical del módulo de taludes
    assert fs_bishop(Talud(7, 90, PerfilSuelo(plano.datos.perfil.estratos)), g["circulo"]) == pytest.approx(g["FS"])
    # el terreno inclinado y el agua lo bajan
    inclinado = estabilidad_pantalla(_pantalla(25, 30, 100, 28, nf=None, beta=15))["FS"]
    assert estabilidad_pantalla(_pantalla(25, 30, 100, 28, beta=15))["FS"] < inclinado < g["FS"]


def test_estratificada_datos_invalidos():
    with pytest.raises(ValueError, match="menor que phi"):
        _pantalla(0, 30, 0, 28, beta=28)
    with pytest.raises(ValueError, match="adhesión"):
        _pantalla(25, 0, 100, 0, adhesiones=(1,))
    with pytest.raises(ValueError, match="No hay equilibrio"):
        _pantalla(5, 0, 5, 0)

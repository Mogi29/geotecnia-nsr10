"""Pruebas de estabilidad de taludes.

Referencias de validación:
- Taylor (1937), número de estabilidad para phi = 0 y círculos de pie:
  m = c / (F gamma H) = 0.261 (beta = 90°) y 0.191 (beta = 60°).
- Talud infinito en arena seca: FS = tan(phi) / tan(beta); un círculo muy
  tendido y superficial tiende a ese valor.
- Para phi = 0, FS = c * (longitud del arco) * R / (momento del peso),
  que se calcula aquí por integración independiente del área deslizante.
"""

import math

import pytest

from geotecnia_nsr10.suelo import Estrato, PerfilSuelo
from geotecnia_nsr10.taludes import (Circulo, Talud, buscar_circulo_critico, dovelas, fs_bishop,
                                     fs_fellenius)


def talud_arcilla(beta, H=10.0):
    return Talud(H, beta, PerfilSuelo([Estrato(30, 18, c=50)]))


def test_geometria():
    t = talud_arcilla(45)
    assert t.x_corona == pytest.approx(10.0)
    assert t.superficie(-3) == 0 and t.superficie(5) == pytest.approx(5.0) and t.superficie(20) == 10
    assert talud_arcilla(90).x_corona == 0.0


def test_phi_cero_coincide_con_integracion_exacta():
    # Un círculo de pie cualquiera sobre un corte de 60°
    t = talud_arcilla(60)
    c = Circulo(1.0, 14.0, math.hypot(1.0, 14.0))
    filas = dovelas(t, c, 40)
    xa = filas[0]["x"] - filas[0]["b"] / 2
    xb = filas[-1]["x"] + filas[-1]["b"] / 2
    # integración independiente: momento del peso y longitud del arco
    N, M = 20000, 0.0
    for i in range(N):
        x = xa + (xb - xa) * (i + 0.5) / N
        h = t.superficie(x) - c.base(x)
        if h > 0:
            M += 18 * h * (xb - xa) / N * (x - c.xc)
    arco = c.R * (math.asin((xb - c.xc) / c.R) - math.asin((xa - c.xc) / c.R))
    exacto = 50 * arco * c.R / M
    assert fs_fellenius(t, c, 40) == pytest.approx(exacto, rel=2e-3)
    # con phi = 0 Bishop y Fellenius son iguales
    assert fs_bishop(t, c, 40) == pytest.approx(fs_fellenius(t, c, 40), rel=1e-9)


@pytest.mark.parametrize("beta, m_taylor", [(90, 0.261), (60, 0.191)])
def test_numero_de_estabilidad_de_taylor(beta, m_taylor):
    r = buscar_circulo_critico(talud_arcilla(beta))
    m = 50 / (r["FS"] * 18 * 10)
    assert m == pytest.approx(m_taylor, rel=0.01)


def test_arena_seca_tiende_al_talud_infinito():
    # beta = 26.57° (2H:1V), phi = 30°: tan30 / 0.5 = 1.1547
    t = Talud(10, math.degrees(math.atan(0.5)), PerfilSuelo([Estrato(30, 18, phi=30)]))
    r = buscar_circulo_critico(t, "bishop")
    assert r["FS"] == pytest.approx(math.tan(math.radians(30)) / 0.5, rel=0.01)
    assert r["FS"] >= math.tan(math.radians(30)) / 0.5 * 0.999


def test_bishop_mayor_o_igual_que_fellenius_y_efecto_del_agua():
    seco = Talud(10, 30, PerfilSuelo([Estrato(30, 18, gamma_sat=20, c=10, phi=25)]))
    con_nf = Talud(10, 30, PerfilSuelo([Estrato(30, 18, gamma_sat=20, c=10, phi=25)],
                                       nivel_freatico=10))
    c = Circulo(2.0, 16.0, math.hypot(2.0, 16.0 + 3.0))  # círculo de base, 3 m bajo el pie
    assert fs_bishop(seco, c) >= fs_fellenius(seco, c)
    # la presión de poros bajo el pie reduce la resistencia
    assert fs_bishop(con_nf, c) < fs_bishop(seco, c)
    assert any(d["u"] > 0 for d in dovelas(con_nf, c))


def test_errores():
    with pytest.raises(ValueError):
        Talud(10, 95, PerfilSuelo([Estrato(30, 18, c=50)]))
    with pytest.raises(ValueError, match="nivel freático"):
        Talud(10, 30, PerfilSuelo([Estrato(30, 18, c=50)], nivel_freatico=5))
    with pytest.raises(ValueError, match="altura del talud"):
        Talud(10, 45, PerfilSuelo([Estrato(8, 18, c=10, phi=25)]))
    t = talud_arcilla(45)
    with pytest.raises(ValueError):
        dovelas(t, Circulo(50, 50, 1))  # no corta el talud
    with pytest.raises(ValueError):
        buscar_circulo_critico(t, "janbu")


def test_spencer():
    from geotecnia_nsr10.taludes import fs_spencer, spencer
    # phi = 0: los tres métodos coinciden (FS = suma c l / suma W sen a para cualquier theta)
    t0 = Talud(10, 45, PerfilSuelo([Estrato(20, 18, c=50)]))
    c0 = Circulo(5.0, 15.0, math.hypot(5.0, 15.0))
    assert fs_spencer(t0, c0) == pytest.approx(fs_bishop(t0, c0), rel=1e-6)
    assert fs_spencer(t0, c0) == pytest.approx(fs_fellenius(t0, c0), rel=1e-6)
    # suelo c-phi seco: con theta = 0 la ecuación de momentos de Spencer es la de Bishop
    # (la diferencia por dovela es W tan(phi) (cos² a - 1 + sen² a) = 0)
    t = Talud(10, 45, PerfilSuelo([Estrato(20, 18, c=10, phi=30)]))
    c = Circulo(-3.0, 16.5, math.hypot(-3.0, 16.5))
    r = spencer(t, c)
    assert r["FS_momentos_0"] == pytest.approx(fs_bishop(t, c), rel=1e-6)
    # en la solución se cumplen el equilibrio de fuerzas y el de momentos
    th, F = math.radians(r["theta"]), r["FS"]
    Q = []
    for d in dovelas(t, c):
        a, tg = d["alpha"], math.tan(math.radians(d["phi"]))
        m = max(math.cos(a - th) + math.sin(a - th) * tg / F, 0.2 if a < 0 else -math.inf)
        Q.append(((d["c"] * d["l"] + d["W"] * math.cos(a) * tg - F * d["W"] * math.sin(a)) / (F * m), a))
    escala = sum(abs(q) for q, _ in Q)
    assert abs(sum(q for q, _ in Q)) / escala < 1e-5
    assert abs(sum(q * math.cos(a - th) for q, a in Q)) / escala < 1e-5
    # Spencer queda muy cerca de Bishop en círculos (menos del 1 %) y theta es positivo
    assert F == pytest.approx(fs_bishop(t, c), rel=0.01) and 0 < r["theta"] < 60
    # la búsqueda con Spencer usa el círculo de Bishop
    b = buscar_circulo_critico(t, "bishop")
    s = buscar_circulo_critico(t, "spencer")
    assert s["circulo"] == b["circulo"] and s["FS"] == pytest.approx(fs_spencer(t, b["circulo"]))


def test_phi_cero_con_sismo_y_sobrecargas_coincide_con_integracion_exacta():
    # FS = c (arco) R / M, con M integrado aparte: peso, sobrecargas e inercia
    # kh de cada elemento con su propio brazo respecto al centro
    from geotecnia_nsr10.empujes import SobrecargaFranja
    from geotecnia_nsr10.taludes import fs_spencer
    kh, q, franja = 0.2, 15.0, SobrecargaFranja(40.0, 2.0, 1.0)
    t = Talud(10, 60, PerfilSuelo([Estrato(30, 18, c=50)]), kh, q, franja)
    c = Circulo(1.0, 14.0, math.hypot(1.0, 14.0))
    filas = dovelas(t, c, 200)
    xa = filas[0]["x"] - filas[0]["b"] / 2
    xb = filas[-1]["x"] + filas[-1]["b"] / 2
    N, M = 20000, 0.0
    dx = (xb - xa) / N
    for i in range(N):
        x = xa + (i + 0.5) * dx
        ys, yb = t.superficie(x), c.base(x)
        W = 18 * (ys - yb) * dx
        Q = ((q if x > t.x_corona else 0) + (40 if 1 < x - t.x_corona < 3 else 0)) * dx
        M += (W + Q) * (x - c.xc) + kh * (W * (c.yc - (ys + yb) / 2) + Q * (c.yc - ys))
    arco = c.R * (math.asin((xb - c.xc) / c.R) - math.asin((xa - c.xc) / c.R))
    exacto = 50 * arco * c.R / M
    for fs in (fs_fellenius, fs_bishop, fs_spencer):
        assert fs(t, c, 200) == pytest.approx(exacto, rel=1e-3)
    # la sobrecarga total no depende de cómo corten las dovelas los bordes
    assert t.carga_corona(-5, t.x_corona + 10) == pytest.approx(15 * 10 + 40 * 2)
    assert t.carga_corona(-5, t.x_corona) == 0


def test_arena_seca_con_sismo_tiende_al_talud_infinito():
    # talud infinito seudoestático: FS = (cos b - kh sen b) tan(phi) / (sen b + kh cos b)
    kh, b = 0.15, math.atan(0.5)
    t = Talud(10, math.degrees(b), PerfilSuelo([Estrato(30, 18, phi=35)]), kh)
    infinito = ((math.cos(b) - kh * math.sin(b)) * math.tan(math.radians(35))
                / (math.sin(b) + kh * math.cos(b)))
    for metodo in ("bishop", "spencer"):
        assert buscar_circulo_critico(t, metodo)["FS"] == pytest.approx(infinito, rel=0.01)


def test_spencer_con_sismo_y_sobrecarga():
    from geotecnia_nsr10.taludes import spencer
    t = Talud(10, 45, PerfilSuelo([Estrato(20, 18, c=25, phi=30)]), kh=0.15, q=20)
    c = Circulo(-3.0, 16.5, math.hypot(-3.0, 16.5))
    r = spencer(t, c)
    # con theta = 0 el equilibrio de momentos de Spencer sigue siendo el de Bishop
    assert r["FS_momentos_0"] == pytest.approx(fs_bishop(t, c), rel=1e-6)
    # en la solución: suma Q = 0 y suma [Q cos(a - theta) + E e / R] = 0
    th, F = math.radians(r["theta"]), r["FS"]
    fuerzas = momentos = escala = 0.0
    for d in dovelas(t, c):
        a, tg = d["alpha"], math.tan(math.radians(30))
        N = d["W"] * math.cos(a) - d["E"] * math.sin(a)
        T = d["W"] * math.sin(a) + d["E"] * math.cos(a)
        Q = (25 * d["l"] + N * tg - F * T) / (F * (math.cos(a - th) + math.sin(a - th) * tg / F))
        carga = t.carga_corona(d["x"] - d["b"] / 2, d["x"] + d["b"] / 2)
        Ee = 0.15 * ((d["W"] - carga) * d["h"] / 2 + carga * d["h"])
        fuerzas += Q
        momentos += Q * math.cos(a - th) + Ee / c.R
        escala += abs(Q)
    assert abs(fuerzas) / escala < 1e-5 and abs(momentos) / escala < 1e-5


def test_errores_de_sismo_y_sobrecarga():
    perfil = PerfilSuelo([Estrato(30, 18, c=50)])
    for datos in ({"kh": -0.1}, {"kh": 1.0}, {"q": -5}):
        with pytest.raises(ValueError, match="kh"):
            Talud(10, 45, perfil, **datos)


def test_circulo_critico_que_roza_el_fondo_del_perfil():
    # antes la búsqueda (30 dovelas) aceptaba un círculo que el cálculo final (40) rechazaba
    t = Talud(10, 30, PerfilSuelo([Estrato(20, 18, c=50)]), kh=0.15)
    r = buscar_circulo_critico(t)
    assert r["circulo"].yc - r["circulo"].R >= -10 - 1e-9


def test_busqueda_con_centros_altos():
    # talud tendido con sismo y sobrecarga: el centro crítico está a más de 4 H
    # (con la malla hasta 3 H daba 0.962; hasta 10 H, 0.952)
    t = Talud(10, 20, PerfilSuelo([Estrato(30, 18, c=10, phi=25)]), kh=0.3, q=50)
    assert buscar_circulo_critico(t)["FS"] == pytest.approx(0.952, abs=0.002)


def test_linea_piezometrica():
    estratos = [Estrato(4, 17, gamma_sat=19, c=5, phi=28), Estrato(26, 18, gamma_sat=20, c=10, phi=25)]
    # una línea horizontal a la altura del pie es el nivel freático a H
    c = Circulo(2.0, 16.0, math.hypot(2.0, 16.0 + 3.0))
    nf = Talud(10, 30, PerfilSuelo(estratos, nivel_freatico=10))
    linea = Talud(10, 30, PerfilSuelo(estratos), piezometrica=((0, 0), (20, 0)))
    assert fs_bishop(linea, c) == pytest.approx(fs_bishop(nf, c), rel=1e-12)
    # columna a mano en x = 20 (corona), agua en y = 4 (z = 6): 4 m de 17, 2 de 18, resto saturado
    t = Talud(10, 30, PerfilSuelo(estratos), piezometrica=((0, 0), (20, 4)))
    assert t.columna(20.0, 1.0)[0] == pytest.approx(17 * 4 + 18 * 2 + 20 * 3)
    assert t.suelo(20.0, 1.0)[2] == pytest.approx(9.81 * 3)
    assert t.suelo(10.0, 1.0)[2] == pytest.approx(9.81 * 1)
    assert t.nivel_agua(-5) == 0 and t.nivel_agua(50) == 4
    # una línea por encima del terreno se recorta en la superficie
    assert Talud(10, 30, PerfilSuelo(estratos), piezometrica=((0, 20),)).nivel_agua(5) == pytest.approx(
        5 * math.tan(math.radians(30)))
    assert fs_bishop(t, c) < fs_bishop(nf, c)
    with pytest.raises(ValueError, match="no los dos"):
        Talud(10, 30, PerfilSuelo(estratos, nivel_freatico=10), piezometrica=((0, 0),))
    with pytest.raises(ValueError, match="izquierda a derecha"):
        Talud(10, 30, PerfilSuelo(estratos), piezometrica=((5, 0), (0, 0)))


def test_probabilidad_de_falla_con_phi_cero():
    # con phi = 0 el FS es proporcional a c, así que también es lognormal y
    # pf = Phi(-ln(FS mediano) / zeta), con zeta^2 = ln(1 + cov^2)
    from statistics import NormalDist

    from geotecnia_nsr10.taludes import probabilidad_falla
    t = talud_arcilla(60)
    c = Circulo(1.0, 14.0, math.hypot(1.0, 14.0))
    r = probabilidad_falla(t, cov_c=0.30, cov_phi=0, n=4000, circulo=c)
    FS = fs_bishop(t, c)
    z2 = math.log(1 + 0.3 ** 2)
    exacta = NormalDist().cdf(-(math.log(FS) - z2 / 2) / math.sqrt(z2))
    assert abs(r["pf"] - exacta) < 3 * math.sqrt(exacta * (1 - exacta) / 4000)
    assert r["media"] == pytest.approx(FS, rel=0.02)
    assert r["desviacion"] == pytest.approx(0.3 * FS, rel=0.05)
    assert probabilidad_falla(t, 0.3, 0, 4000, c)["pf"] == r["pf"]  # semilla fija
    with pytest.raises(ValueError):
        probabilidad_falla(t, cov_c=0, cov_phi=0)


def _con_embalse(embalse, piezometrica=None, c=10, phi=25, gamma=18):
    return Talud(10, 30, PerfilSuelo([Estrato(30, gamma, gamma_sat=20, c=c, phi=phi)]), embalse=embalse,
                 piezometrica=piezometrica)


@pytest.mark.parametrize("circulo", [Circulo(6.0, 20.0, math.hypot(6, 20)), Circulo(7.0, 18.0, 21.0)])
def test_talud_sumergido_igual_a_seco_con_peso_sumergido(circulo):
    seco = Talud(10, 30, PerfilSuelo([Estrato(30, 20 - 9.81, c=10, phi=25)]))
    for embalse in (10.0, 14.0):
        assert fs_bishop(_con_embalse(embalse), circulo, 2000) == pytest.approx(fs_bishop(seco, circulo, 2000), rel=1e-4)


def test_embalse_parcial_phi_cero_contra_los_momentos_del_agua():
    # el empuje del agua sobre la cara resiste: momento de la presión hidrostática respecto al centro
    c, yw = Circulo(6.0, 20.0, math.hypot(6, 20)), 6.0
    filas = dovelas(_con_embalse(yw, c=40, phi=0, gamma=20), c, 4000)
    sin = dovelas(Talud(10, 30, PerfilSuelo([Estrato(30, 20, c=40)])), c, 4000)
    M, n, t = 0.0, 20000, math.tan(math.radians(30))
    for i in range(n):  # sobre la cara, de y = 0 a y = yw (círculo de pie: el terreno del frente no entra)
        y = yw * (i + 0.5) / n
        p, dy = 9.81 * (yw - y), yw / n
        M += p * dy / t * (c.xc - y / t) + p * dy * (c.yc - y)
    actua = [sum(d["mueve"] for d in f) * c.R for f in (filas, sin)]
    # el círculo también sale por delante del pie, donde el agua pesa p = 9.81 yw
    xa = filas[0]["x"] - filas[0]["b"] / 2
    M += 9.81 * yw * (-xa) * (c.xc - xa / 2)
    assert actua[1] - actua[0] == pytest.approx(M, rel=2e-3)


def test_desembalse_rapido_es_mas_critico():
    c = Circulo(6.0, 20.0, math.hypot(6, 20))
    con = fs_bishop(_con_embalse(8.0), c)
    sin = fs_bishop(_con_embalse(None, ((0.0, 0.0), (8 / math.tan(math.radians(30)), 8.0))), c)
    assert sin < con


def test_embalse_invalido():
    with pytest.raises(ValueError):
        _con_embalse(0.0)
    with pytest.raises(ValueError):
        Talud(10, 30, PerfilSuelo([Estrato(30, 18, gamma_sat=20, c=10)], nivel_freatico=12), embalse=5)

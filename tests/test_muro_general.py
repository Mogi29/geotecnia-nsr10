"""Estabilidad general del conjunto muro-terreno.

Validación: si el muro pesa lo mismo que el suelo, el conjunto es un corte
vertical en un perfil de estratos, que resuelve taludes (ya validado con Taylor).
"""

import math

import pytest

from geotecnia_nsr10.empujes import SobrecargaFranja
from geotecnia_nsr10.muros import (ConjuntoMuro, MuroGravedad, MuroVoladizo, Relleno, SueloFundacion,
                                   estabilidad_general)
from geotecnia_nsr10.suelo import Estrato, PerfilSuelo
from geotecnia_nsr10.taludes import Circulo, Talud, dovelas, fs_bishop, fs_spencer


def test_muro_del_mismo_peso_es_un_corte_vertical():
    # cuerpo rectangular de 1 x 5 m sin desplante, con la cara delantera en x = 0
    muro = MuroGravedad(5.0, 1.0, 0.0, 0.0, gamma_concreto=18)
    conjunto = ConjuntoMuro(muro, Relleno(18, 32), SueloFundacion(19, 25, 10, D=0.0), 0.15, 12,
                            SobrecargaFranja(30, 2, 1))
    # en el muro la franja se mide desde la cara trasera (x = 1) y la uniforme empieza ahí
    corte = Talud(5.0, 90, PerfilSuelo([Estrato(5, 18, phi=32), Estrato(15, 19, c=10, phi=25)]), 0.15, 0,
                  SobrecargaFranja(30, 2, 2))
    c = Circulo(-0.5, 7.0, math.hypot(1.5, 7.5))
    sin_q = ConjuntoMuro(muro, conjunto.relleno, conjunto.fundacion, 0.15, 0, conjunto.franja)
    assert fs_bishop(sin_q, c) == pytest.approx(fs_bishop(corte, c), rel=2e-3)
    assert fs_spencer(sin_q, c) == pytest.approx(fs_spencer(corte, c), rel=2e-3)
    assert fs_bishop(conjunto, c) < fs_bishop(sin_q, c)


def test_peso_de_las_dovelas():
    # peso total de la masa = área de cada material por su gamma, integrada aparte
    muro = MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0)
    t = ConjuntoMuro(muro, Relleno(18, 32, alpha=10), SueloFundacion(19, 30, 20, 1.2))
    c = Circulo(1.0, 8.0, math.hypot(3.4, 8.5))
    filas = dovelas(t, c, 4000)
    xa, xb = filas[0]["x"], filas[-1]["x"]
    concreto = sum(s.area for s in muro.secciones_concreto())
    N, relleno, fundacion = 40000, 0.0, 0.0
    dx = (xb - xa) / N
    for i in range(N):
        x = xa + (i + 0.5) * dx
        yb = c.base(x)
        fundacion += max(0 - yb, 0) * dx
        if x < 0:
            fundacion += (1.2 - max(yb, 0)) * dx
        elif x < 1.0:  # sobre la puntera
            fundacion += 0.7 * dx
        elif x < 1.15:  # delante de la pantalla inclinada, hasta D
            fundacion += max(1.2 - (0.5 + (x - 1.0) / 0.15 * 4), 0) * dx
        if x > 1.4:
            relleno += (4.5 + (x - 1.4) * math.tan(math.radians(10)) - (max(yb, 0) if x > 4.4 else 0.5)) * dx
    assert sum(d["W"] for d in filas) == pytest.approx(24 * concreto + 18 * relleno + 19 * fundacion, rel=1e-3)


def test_busqueda_no_corta_el_muro_y_el_sismo_baja_el_fs():
    muro = MuroVoladizo(4, 0.5, 0.25, 0.40, 1.0, 3.0)
    datos = (muro, Relleno(18, 32), SueloFundacion(18, 30, 20, 1.2), 10.0)
    g = estabilidad_general(*datos)
    c = g["circulo"]
    assert all(c.base(x * muro.B / 20) <= 1e-9 for x in range(21))
    assert g["limites"][0] < 0 and g["limites"][1] > muro.B
    assert estabilidad_general(*datos, kh=0.2)["FS"] < g["FS"]
    with pytest.raises(ValueError, match="corta el muro"):
        fs_bishop(g["conjunto"], Circulo(0.0, 6.0, 5.0))


def test_errores():
    with pytest.raises(ValueError, match="desplante"):
        ConjuntoMuro(MuroGravedad(2.0, 1.0, 0.0, 0.0), Relleno(18, 32), SueloFundacion(18, 30, 0, D=2.5))

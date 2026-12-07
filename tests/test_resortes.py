"""Pruebas del grupo de pilotes por el método de resortes (dado rígido).

Comprobaciones con soluciones cerradas:
- sin carga horizontal, con kv iguales y cabezas articuladas, el reparto axial es el del dado rígido
  N_i = V/n + M x_i / suma x² (cargas_en_pilotes); con cabezas empotradas los momentos en las cabezas
  toman parte de M (suma N_i x_i + suma M_i = M);
- con kv muy grande el dado no gira y cada pilote es un pilote de cabeza empotrada con H/n;
- la rigidez de la cabeza es simétrica (reciprocidad de Maxwell-Betti) y reproduce los desplazamientos
  de la viga sobre resortes.
"""

import pytest

from geotecnia_nsr10.pilotes import Pilote, grupo_py, multiplicador_p
from geotecnia_nsr10.pilotes.lateral import analisis_lateral
from geotecnia_nsr10.pilotes.resortes import grupo_resortes, rigidez_cabeza
from geotecnia_nsr10.suelo import Estrato, PerfilSuelo

PILOTE = Pilote(0.6, 15)
NH = 8000.0


def test_rigidez_cabeza_simetrica_y_consistente():
    K = rigidez_cabeza(PILOTE, nh=NH)
    assert K[0][1] == pytest.approx(K[1][0], rel=1e-6)
    # con la rigidez se recupera el desplazamiento que da la viga con H = 100, M = 50
    r = analisis_lateral(PILOTE, 100, 50, nh=NH)
    y, phi = r.y_cabeza, -r.theta_cabeza
    assert K[0][0] * y + K[0][1] * phi == pytest.approx(100, rel=1e-6)
    assert K[1][0] * y + K[1][1] * phi == pytest.approx(50, rel=1e-6)
    # articulada: solo la rigidez lateral de la cabeza libre
    Ka = rigidez_cabeza(PILOTE, nh=NH, union="articulada")
    assert Ka[0][0] == pytest.approx(1 / analisis_lateral(PILOTE, 1, 0, nh=NH).y_cabeza)


def test_sin_carga_horizontal_reparto_del_dado_rigido():
    xs = [-1.8, 0.0, 1.8]
    r = grupo_resortes(PILOTE, xs, kv=150e3, V=2400, M=360, nh=NH, union="articulada")
    sx2 = sum(x * x for x in xs)
    for p in r.pilotes:
        assert p["N"] == pytest.approx(2400 / 3 + 360 * p["x"] / sx2, rel=1e-6)
        assert p["H"] == pytest.approx(0, abs=1e-9) and p["M"] == 0
    assert r.w == pytest.approx(2400 / 3 / 150e3, rel=1e-6)
    # empotradas: el giro del dado induce momentos en las cabezas, que toman parte de M
    r = grupo_resortes(PILOTE, xs, kv=150e3, V=2400, M=360, nh=NH)
    assert sum(p["N"] * p["x"] + p["M"] for p in r.pilotes) == pytest.approx(360, rel=1e-6)
    assert sum(p["N"] for p in r.pilotes) == pytest.approx(2400, rel=1e-9)
    assert sum(p["H"] for p in r.pilotes) == pytest.approx(0, abs=1e-6)
    assert max(p["N"] for p in r.pilotes) < 2400 / 3 + 360 * 1.8 / sx2


def test_kv_muy_grande_cada_pilote_empotrado_con_h_sobre_n():
    r = grupo_resortes(PILOTE, [-1.5, 1.5], kv=1e12, V=1000, H=120, nh=NH)
    emp = analisis_lateral(PILOTE, 60, nh=NH, cabeza="empotrada")
    assert r.omega == pytest.approx(0, abs=1e-9)
    assert r.u == pytest.approx(emp.y_cabeza, rel=1e-4)
    for p in r.pilotes:
        assert p["H"] == pytest.approx(60, rel=1e-4)
        # momento de empotramiento en la cabeza, con el signo de Das (negativo con H positiva)
        assert p["M"] == pytest.approx(emp.M_cabeza, rel=1e-3) and p["M"] < 0
    # equilibrio global
    assert sum(p["N"] for p in r.pilotes) == pytest.approx(1000)
    assert sum(p["H"] for p in r.pilotes) == pytest.approx(120)


def test_errores():
    with pytest.raises(ValueError):
        grupo_resortes(PILOTE, [0.0], kv=1e5, V=100, nh=NH)
    with pytest.raises(ValueError):
        grupo_resortes(PILOTE, [-1, 1], kv=0, V=100, nh=NH)
    with pytest.raises(ValueError):
        rigidez_cabeza(PILOTE, nh=NH, union="soldada")


def test_multiplicadores_de_grupo():
    # GEC 9 y AASHTO: 3D y 5D; a 4D, el promedio
    assert [multiplicador_p(i, 3) for i in (1, 2, 3, 4)] == pytest.approx([0.8, 0.4, 0.3, 0.3])
    assert [multiplicador_p(i, 8) for i in (1, 2, 3)] == pytest.approx([1.0, 0.85, 0.7])
    assert multiplicador_p(2, 4) == pytest.approx(0.625)


def test_grupo_con_curvas_py():
    perfil = PerfilSuelo([Estrato(30, 18, phi=32)])
    # separados 5D con carga pequeña: Pm = 1 y 0.85, casi igual al modelo lineal
    xs = [-1.5, 1.5]
    chica = grupo_py(PILOTE, perfil, xs, 1e12, 100, 2, k=6000)
    assert [p["Pm"] for p in chica.pilotes] == pytest.approx([0.85, 1.0])
    # con kv muy grande cada pilote es empotrado: su k es Pm p/y, y las dos cabezas se mueven lo mismo
    for p in chica.pilotes:
        solo = analisis_lateral(PILOTE, p["H"], nh=p["Pm"] * 6000, cabeza="empotrada")
        assert solo.y_cabeza == pytest.approx(chica.u, rel=0.01)
    # con carga grande: equilibrio, la fila delantera toma más y se mueve más que con k lineal
    xs = [-1.8, 0.0, 1.8] * 3
    r = grupo_py(PILOTE, perfil, xs, 150e3, 4000, 1500, 200, k=6000)
    assert sum(p["H"] for p in r.pilotes) == pytest.approx(1500, rel=1e-6)
    assert r.pilotes[2]["H"] > r.pilotes[1]["H"] > r.pilotes[0]["H"]
    assert r.u > grupo_resortes(PILOTE, xs, 150e3, 4000, 1500, 200, nh=6000).u
    # la fuerza en sentido contrario da lo mismo, reflejado
    inv = grupo_py(PILOTE, perfil, xs, 150e3, 4000, -1500, -200, k=6000)
    assert inv.pilotes[0]["H"] == pytest.approx(-r.pilotes[2]["H"], rel=1e-6)


def test_una_fila_articulada_no_es_estable():
    with pytest.raises(ValueError, match="estable"):
        grupo_resortes(PILOTE, [0.0, 0.0], kv=1e5, V=100, H=10, nh=NH, union="articulada")

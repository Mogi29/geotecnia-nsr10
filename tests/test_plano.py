"""Plano DXF de la zapata: lo dibujado debe coincidir con el resultado del cálculo."""

import io

import pytest

from geotecnia_nsr10.superficiales import Cargas, Columna, Materiales, Opciones, disenar_zapata, plano_zapata, revisar_zapata
from geotecnia_nsr10.superficiales.plano import posiciones_barras

ezdxf = pytest.importorskip("ezdxf")

CASOS = {
    "cuadrada": (Cargas(600, 300), Columna(0.4, 0.4), Opciones()),
    "banda en x, con sismo": (Cargas(900, 400, PE=50, MxE=200), Columna(0.5, 0.3), Opciones(relacion_LB=1.6)),
    "con ganchos": (Cargas(120, 60), Columna(0.3, 0.3), Opciones(Df=1.0)),
}


def leer(datos):
    doc = ezdxf.read(io.StringIO(datos.decode("utf-8")))
    assert not doc.audit().errors
    return doc, [t.dxf.text for t in doc.modelspace().query("TEXT")], doc.modelspace().query("MTEXT")[0].text


@pytest.mark.parametrize("caso", CASOS)
def test_plano_igual_al_calculo(caso):
    cargas, col, op = CASOS[caso]
    r = disenar_zapata(cargas, col, q_adm=250, opciones=op)
    doc, textos, notas = leer(plano_zapata(r, col, Materiales(), op, "Bodega", "Ing. Pérez"))
    m = doc.modelspace()
    cotas = sorted(round(c.get_measurement(), 3) for c in m.query("DIMENSION"))
    ax, ay = (r.B - col.c1) / 2, (r.L - col.c2) / 2
    assert cotas == pytest.approx(sorted([ax, col.c1, ax, r.B, ay, col.c2, ay, r.L, r.B, r.h, op.Df, col.c1]), abs=1e-3)
    n = sum(f["cantidad"] for f in r.despiece)
    n_y = sum(f["cantidad"] for f in r.despiece if f["marca"][0] == "Y")
    lineas = [x for x in m.query("LWPOLYLINE") if x.dxf.layer == "ACERO"]
    assert len(lineas) == n + 1 + 2  # planta, la barra x del corte y dos espigas
    assert len(m.query("CIRCLE")) == n_y  # barras y cortadas
    puntos = [p for x in lineas for p in x.get_points("xy")]
    assert min(p[0] for p in puntos) > 0
    largo_corte = [sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in zip(p, p[1:])) for p in (x.get_points("xy") for x in lineas)]
    assert any(v == pytest.approx(r.despiece[0]["longitud"]) for v in largo_corte)  # con sus ganchos
    for f in r.despiece:
        assert f"{f['longitud']:.2f}" in textos and any(t.startswith(f"{f['marca']}: {f['cantidad']} {f['barra']} c/") for t in textos)
    assert {"Bodega", "Ing. Pérez"} <= set(textos) and doc.header["$LASTSAVEDBY"] == "Ing. Pérez"
    assert ("NO INCLUYE VERIFICACIÓN SÍSMICA" in notas) == (not cargas.hay_sismo)
    assert "NO CUMPLE: NO CONSTRUIR" not in textos
    # la ventana de la presentación tiene la escala que dice el rótulo
    v = [x for x in doc.layout("A3").query("VIEWPORT") if x.dxf.width == 420][-1]
    assert f"1:{round(v.dxf.view_height / v.dxf.height * 1000)}" in textos


def test_barras_de_la_banda():
    r = disenar_zapata(Cargas(900, 400), Columna(0.5, 0.3), q_adm=250, opciones=Opciones(relacion_LB=1.6))
    p = posiciones_barras(r, "x", 0.075)
    todas = sorted(p["X1"] + p["X2"])
    assert len(p["X1"]) == r.banda["refuerzo_banda"]["n"] and len(p["X2"]) == 2 * r.banda["refuerzo_exterior"]["n"]
    assert max(map(abs, p["X1"])) <= r.B / 2 < min(map(abs, p["X2"])) + 1e-9
    assert todas[-1] == pytest.approx(r.L / 2 - 0.075 - r.banda["refuerzo_exterior"]["db"] / 2)
    separaciones = [b - a for a, b in zip(todas, todas[1:])]
    assert min(separaciones) > 0.05 and max(separaciones) <= r.refuerzo_x["s_max"]


def test_plano_de_una_zapata_que_no_cumple():
    col = Columna(0.4, 0.4)
    r = revisar_zapata(Cargas(600, 300), col, 1.5, 2.0, 0.30, ("#4", 5), ("#4", 5), q_adm=250)
    _, textos, notas = leer(plano_zapata(r, col))
    assert "NO CUMPLE: NO CONSTRUIR" in textos and "banda central" in notas

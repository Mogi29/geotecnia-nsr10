"""Prueba de humo de la app: cada página abre todos sus cuadros con los
valores por defecto sin excepciones ni mensajes de error.

Se salta si Streamlit no está instalado (pip install -e ".[app,dev]")."""

import re
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

PAGINAS = Path(__file__).resolve().parent.parent / "paginas"


@pytest.mark.parametrize("pagina", sorted(p.stem for p in PAGINAS.glob("*.py")))
def test_pagina_abre_todos_los_cuadros(pagina):
    archivo = PAGINAS / f"{pagina}.py"
    claves = re.findall(r'Cuadro\("(\w+)"', archivo.read_text(encoding="utf-8"))
    at = AppTest.from_file(str(archivo), default_timeout=120).run()
    problemas = [f"al abrir: {e.value}" for e in list(at.exception) + list(at.error)]
    for clave in claves:
        botones = [b for b in at.button if b.key == f"{pagina}_cuadro_{clave}"]
        if not botones:
            continue
        at = botones[0].click().run()
        problemas += [f"{clave}: {e.value}" for e in list(at.exception) + list(at.error)]
    assert not problemas, problemas


def test_memoria_en_word():
    docx = pytest.importorskip("docx")
    import io

    from flujo_app import memoria_docx
    proyecto = {"proyecto_nombre": "Bodega", "proyecto_autor": "Ing. Pérez", "proyecto_descripcion": ""}
    datos = memoria_docx("Memoria de prueba", proyecto, "linea 1\n  z =  1.00  S = 2.0 mm")
    doc = docx.Document(io.BytesIO(datos))
    assert doc.core_properties.author == "Ing. Pérez"
    assert doc.core_properties.comments == ""
    texto = "\n".join(p.text for p in doc.paragraphs)
    assert "Proyecto: Bodega" in texto and "z =  1.00  S = 2.0 mm" in texto
    assert doc.sections[0].page_width > doc.sections[0].page_height  # hoja horizontal


def test_memoria_en_pdf():
    from flujo_app import memoria_pdf
    texto = "\n".join(f"linea {i}  phi = 30° $x$" for i in range(120)) + "\n" + "palabra " * 60
    datos = memoria_pdf("Memoria de prueba", {"proyecto_autor": "Autor de prueba"}, texto)
    assert datos.startswith(b"%PDF") and datos.count(b"/Type /Page ") == 3
    assert datos.count(b"(Autor de prueba)") == 3 and b"atplotlib" not in datos  # Author, Creator y Producer
    assert b"atplotlib" not in memoria_pdf("Sin autor", {}, "texto")


def test_unidades_tonf():
    """Los datos guardados siguen en kN y kPa, y lo que se escribe en tonf se convierte."""
    at = AppTest.from_file(str(PAGINAS / "zapatas.py"), default_timeout=120)
    at.session_state["unidades"] = "tonf y kgf/cm²"
    at = at.run()
    at = next(b for b in at.button if b.key == "zapatas_cuadro_cargas").click().run()
    comun = at.session_state["_flujo_zapatas"]["comun"]
    pd_tonf = next(n for n in at.number_input if n.label == "Carga muerta PD [tonf]")
    assert pd_tonf.value == pytest.approx(600 / 9.80665) and comun["PD"] == 600
    at = pd_tonf.set_value(50.0).run()
    assert at.session_state["_flujo_zapatas"]["comun"]["PD"] == pytest.approx(490.3325)
    at = next(b for b in at.button if b.key == "zapatas_cuadro_varias").click().run()
    assert not at.exception
    tabla = at.dataframe[-1].value
    assert tabla["q_max [kgf/cm²]"][0] == pytest.approx(220 / 98.0665, rel=0.03)
    varias = at.session_state["_flujo_zapatas"]["comun"]["varias"]
    assert list(varias["PD [kN]"]) == [600, 450, 300]


@pytest.mark.parametrize("pagina", sorted(p.stem for p in PAGINAS.glob("*.py")))
def test_paginas_en_tonf(pagina):
    archivo = PAGINAS / f"{pagina}.py"
    at = AppTest.from_file(str(archivo), default_timeout=120)
    at.session_state["unidades"] = "tonf y kgf/cm²"
    at = at.run()
    for _ in range(2 if pagina == "zapatas" else 1):  # la segunda vuelta abre los cuadros con los datos ya convertidos de ida y vuelta
        for clave in re.findall(r'Cuadro\("(\w+)"', archivo.read_text(encoding="utf-8")):
            for b in [b for b in at.button if b.key == f"{pagina}_cuadro_{clave}"]:
                at = b.click().run()
                assert not list(at.exception) + list(at.error), clave


def test_tabla_en_tonf_no_redondea(monkeypatch):
    import unidades_app as u
    monkeypatch.setitem(u.st.session_state, "unidades", u.SISTEMAS[1])
    df = pd.DataFrame({"P [kN]": [600.0, None], "c [m]": [0.4, 0.4]})
    t, config = u.convertir_tabla(df, {"P [kN]": u.st.column_config.NumberColumn(min_value=0.0, step=10.0)})
    assert t["P [tonf]"][0] == pytest.approx(61.183, abs=1e-3) and config["P [tonf]"]["type_config"]["step"] == 0.001
    pd.testing.assert_frame_equal(u.tabla_en_si(t, list(df.columns)), df)


def test_excel():
    openpyxl = pytest.importorskip("openpyxl")
    import io

    from unidades_app import excel
    libro = openpyxl.load_workbook(io.BytesIO(excel({"Zapatas": pd.DataFrame({"Zapata": ["Z-1"], "B [m]": [2.05]})},
                                                    "Autor de prueba")))
    assert libro["Zapatas"]["B2"].value == 2.05
    assert libro.properties.creator == libro.properties.lastModifiedBy == "Autor de prueba"


# (página, cuadro, datos que se cambian): opciones que los valores por defecto no abren
CPT = pd.DataFrame([(0.5 * i, 1.0 if i < 15 else 12.0, 20.0 if i < 15 else 60.0) for i in range(1, 41)],
                   columns=["z [m]", "qc [MPa]", "fs [kPa]"])

OPCIONES = [
    ("zapatas", "dimensionamiento", {"tarea": "Revisar"}),
    ("zapatas", "memoria", {"tarea": "Revisar", "h_dada": 0.3}),
    ("zapatas", "varias", {"modo": "Perfil de suelo con nivel freático"}),
    ("zapatas", "asentamientos", {"modo": "Perfil de suelo con nivel freático", "s_max_mm": 10.0}),
    ("medianeras", "viga", {"tipo": "Combinada"}),
    ("medianeras", "dimensionamiento", {"tipo": "Combinada"}),
    ("medianeras", "despiece", {"tipo": "Combinada"}),
    ("medianeras", "memoria", {"tipo": "Esquinera"}),
    ("medianeras", "dimensionamiento", {"modo": "Perfil de suelo con nivel freático"}),
    ("medianeras", "cimentacion", {"modo": "Perfil de suelo con nivel freático"}),
    ("medianeras", "dimensionamiento", {"tipo": "Combinada", "trapezoidal": True, "PDb": 250.0, "PLb": 100.0,
                                        "modo": "Perfil de suelo con nivel freático"}),
    ("medianeras", "viga", {"con_viga": False, "PD": 40.0, "PL": 20.0, "rel": 2.0}),
    ("taludes", "memoria", {"agua": "embalse"}),
    ("taludes", "analisis", {"agua": "linea", "q": 10.0, "qf": 30.0, "sismo": True}),
    ("muros", "dimensionamiento", {"hw": 2.0, "llave": 0.5}),
    ("muros", "memoria", {"tipo": "gravedad", "hw": 1.0}),
    ("pantallas", "verificaciones", {"anclada": True, "h_agua": 1.0}),
    ("pantallas", "verificaciones", {"anclada": True, "arcilla": True, "h_agua": 1.0, "inc": 5.0}),
    ("pantallas", "memoria", {"anclada": True}),
    ("muro_pantalla", "verificaciones", {"beta": 0.0, "hay_nf": False, "inc": 15.0, "rel_delta": 0.5}),
    ("muro_pantalla", "memoria", {"espesor": 0.2}),
    ("licuacion", "deformaciones", {"metodo": "idriss", "pendiente": 1.0, "cara_H": 3.0, "cara_L": 30.0}),
    ("pilotes", "capacidad", {"T": 100.0, "cpt": CPT}),
    ("pilotes", "lateral", {"modelo_k": "py", "ciclica": True}),
    ("pilotes", "memoria", {"modelo_k": "py", "T": 100.0, "cpt": CPT}),
    ("grupo_pilotes", "diseno_pilote", {"H_res": 400.0, "E_sis": 50.0}),
    ("grupo_pilotes", "resortes", {"H_res": 0.0, "Hy_res": 100.0, "MxD": 50.0, "suelo_res": "py", "ciclica_res": True}),
    ("grupo_pilotes", "memoria", {"Hy_res": 60.0, "seccion": "cuadrada"}),
    ("licuacion", "memoria", {"metodo": "idriss"}),
]


@pytest.mark.parametrize("pagina, cuadro, datos", OPCIONES)
def test_opciones_de_la_pagina(pagina, cuadro, datos):
    at = AppTest.from_file(str(PAGINAS / f"{pagina}.py"), default_timeout=120).run()
    estado = at.session_state[f"_flujo_{pagina}"]
    for nombre, valor in datos.items():
        destino = estado["comun"] if nombre in estado["comun"] else estado["etapas"][0]
        assert nombre in destino, nombre
        destino[nombre] = valor
    at = next(b for b in at.button if b.key == f"{pagina}_cuadro_{cuadro}").click().run()
    assert not list(at.exception), [e.value for e in at.exception]
    assert estado["activo"] == cuadro
    # un "no cumple" se muestra con st.error y es un resultado válido
    assert not [e.value for e in at.error if "no cumple" not in e.value.lower() and "mínimo" not in e.value]


def test_zapata_con_sismo():
    at = AppTest.from_file(str(PAGINAS / "zapatas.py"), default_timeout=120).run()
    at = next(b for b in at.button if b.key == "zapatas_cuadro_cargas").click().run()
    at = next(n for n in at.number_input if n.label == "MxE [kN·m]").set_value(250.0).run()
    at = next(b for b in at.button if b.key == "zapatas_cuadro_dimensionamiento").click().run()
    assert not at.exception and not at.error
    assert "D+0.7E" in list(at.dataframe[-1].value["Combinación"])

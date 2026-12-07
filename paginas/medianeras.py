"""Módulo de zapatas medianeras, esquineras y combinadas (NSR-10), con el marco
de cuadros de flujo_app.py (sin etapas)."""

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from matplotlib.patches import Polygon, Rectangle

from ayuda_app import encabezado
from flujo_app import Cuadro, Flujo, Opcion
from geotecnia_nsr10.estructural.columna import texto_transferencia
from geotecnia_nsr10.suelo import PerfilSuelo
from geotecnia_nsr10.superficiales import Cargas, Columna, Materiales, Opciones, disenar_combinada, disenar_medianera
from geotecnia_nsr10.superficiales.diseno import texto_geotecnia
from geotecnia_nsr10.superficiales.medianeras import texto_punzonamiento
from utilidades_app import COLUMNAS, config_estratos, estratos_desde_tabla, mostrar_tabla

encabezado("Zapatas medianeras y combinadas (NSR-10)", "medianeras", nivel="title")

TIPOS = ["Medianera", "Esquinera", "Combinada"]
MODOS = ["Dada por el estudio de suelos", "Perfil de suelo con nivel freático"]
ESTRATOS = pd.DataFrame([
    ["Relleno", 1.0, 17.0, None, 0.0, 0.0, None, None, None, None, None, None],
    ["Arena", 14.0, 18.0, 20.0, 0.0, 30.0, 25000.0, None, None, None, None, None],
], columns=list(COLUMNAS))
CUADROS = [
    Cuadro("proyecto", "Proyecto", ":material/description:", 0),
    Cuadro("configuracion", "Configuración", ":material/settings:", 0),
    Cuadro("cimentacion", "Suelo y cimentación", ":material/foundation:", 1),
    Cuadro("geometria", "Columnas", ":material/view_column:", 1),
    Cuadro("material", "Material", ":material/texture:", 1),
    Cuadro("cargas", "Cargas", ":material/download:", 2),
    Cuadro("dimensionamiento", "Dimensionamiento", ":material/square_foot:", 3),
    Cuadro("viga", "Viga o diagramas", ":material/show_chart:", 3),
    Cuadro("despiece", "Refuerzo y cantidades", ":material/table_chart:", 3),
    Cuadro("memoria", "Memoria de cálculo", ":material/article:", 4),
]
CONFIGURACION = [
    Opcion("tipo", "Tipo de zapata", st.selectbox, {
        "help": "Medianera: columna en un borde. Esquinera: columna en una esquina. Combinada: una zapata "
                "para dos columnas."}, (TIPOS,)),
    Opcion("con_viga", "Con viga de contrapeso (medianera y esquinera)", st.checkbox, {
        "help": "La viga va hasta una columna interior y toma el momento de la excentricidad. Sin ella la zapata "
                "solo sirve con cargas pequeñas."}),
    Opcion("trapezoidal", "Permitir planta trapezoidal (combinada)", st.checkbox, {
        "help": "Si la columna 1 tiene más carga, la zapata es más ancha de su lado para que la presión quede uniforme. Sin "
                "marcar, es rectangular y la presión queda trapezoidal."}),
    Opcion("modo", "Presión admisible", st.selectbox, {
        "help": "Del estudio de suelos, o calculada con la ecuación general para un perfil de estratos, que también da "
                "los asentamientos."}, (MODOS,)),
    Opcion("FS", "Factor de seguridad de la capacidad portante", st.number_input, {
        "min_value": 1.5, "step": 0.1, "help": "Con perfil de suelo. NSR-10 Tabla H.4.7-1: 3.0 para carga muerta + carga viva "
                                               "normal."}),
    Opcion("s_max_mm", "Asentamiento máximo [mm] (0 = no verificar)", st.number_input, {
        "min_value": 0.0, "step": 5.0, "help": "Asentamiento total admisible, con perfil de suelo."}),
]

f = Flujo("medianeras", CUADROS, comun={
    "tipo": TIPOS[0], "trapezoidal": False, "modo": MODOS[0], "FS": 3.0, "s_max_mm": 25.0, "estratos": ESTRATOS,
    "hay_nf": True, "nf": 2.5, "con_viga": True, "q_adm": 200.0, "Df": 1.5, "rel": 1.0, "sx": 5.0, "sy": 5.0, "bv": 0.40, "hv": 0.60,
    "a1": None, "c1": 0.40, "c2": 0.40, "c1b": 0.40, "c2b": 0.40, "fc": 21.0, "fy": 420.0,
    "PD": 300.0, "PL": 150.0, "MxD": 0.0, "MxL": 0.0, "MyD": 0.0, "MyL": 0.0,
    "PDb": 450.0, "PLb": 225.0, "MxDb": 0.0, "MxLb": 0.0,
})
combinada = f.valor("tipo") == "Combinada"

with f.cuadro:
    if f.activo == "proyecto":
        encabezado("Proyecto", "uso")
        f.cuadro_proyecto()

    elif f.activo == "configuracion":
        encabezado("Configuración", "medianeras")
        f.cuadro_configuracion(CONFIGURACION, "Concreto según el Título C de la NSR-10.")

    elif f.activo == "cimentacion":
        encabezado("Suelo y cimentación", "medianeras")
        c1, c2, c3 = st.columns(3)
        if f.valor("modo") == MODOS[0]:
            f.widget(c1.number_input, "q_adm", "q_adm [kPa]", min_value=10.0, step=10.0,
                     help="Presión admisible bruta recomendada por el estudio de suelos.")
        elif f.widget(c1.checkbox, "hay_nf", "Hay nivel freático", help="Si no se marca, se supone profundo."):
            f.widget(c1.number_input, "nf", "Profundidad del nivel freático [m]", min_value=0.0, step=0.1,
                     help="Desde la superficie del terreno.")
        f.widget(c2.number_input, "Df", "Profundidad de desplante Df [m]", min_value=0.5, step=0.1,
                 help="De la superficie del terreno a la base de la zapata.")
        if combinada:
            f.widget(c3.number_input, "a1", "Del borde al eje de la columna 1 [m]", min_value=0.05, step=0.05,
                     placeholder="c1/2", help="Vacío: la columna 1 queda en el borde (medianera).")
        else:
            f.widget(c3.number_input, "rel", "Relación L/B deseada", min_value=0.5, max_value=4.0, step=0.1,
                     help="L va a lo largo del borde del predio y B hacia adentro.")
            if f.valor("con_viga"):
                c1, c2 = st.columns(2)
                f.widget(c1.number_input, "bv", "Ancho de la viga [m]", min_value=0.2, step=0.05,
                         help="Viga de contrapeso, de sección rectangular.")
                f.widget(c2.number_input, "hv", "Altura de la viga [m]", min_value=0.3, step=0.05)
        if f.valor("modo") == MODOS[1]:
            st.caption("Estratos de arriba hacia abajo, al menos hasta Df + B. Para los asentamientos: E en los estratos bajo "
                       "la base, y Cc y e0 (y Cr, OCR si es sobreconsolidado) en los compresibles.")
            f.tabla("estratos", num_rows="dynamic", hide_index=True, width="stretch", column_config=config_estratos(ESTRATOS))

    elif f.activo == "geometria":
        encabezado("Columnas", "medianeras")
        c1, c2 = st.columns(2)
        nombre = " de la columna 1" if combinada else ""
        f.widget(c1.number_input, "c1", f"c1{nombre} (dirección x) [m]", min_value=0.15, step=0.05,
                 help="x va del borde del predio hacia adentro; en la combinada, de la columna 1 a la 2.")
        f.widget(c2.number_input, "c2", f"c2{nombre} (dirección y) [m]", min_value=0.15, step=0.05)
        if combinada:
            f.widget(c1.number_input, "c1b", "c1 de la columna 2 (dirección x) [m]", min_value=0.15, step=0.05)
            f.widget(c2.number_input, "c2b", "c2 de la columna 2 (dirección y) [m]", min_value=0.15, step=0.05)
        if combinada or f.valor("con_viga"):
            f.widget(c1.number_input, "sx", "Distancia entre ejes en x [m]", min_value=1.0, step=0.1,
                     help="A la columna interior que recibe la viga, o entre las dos columnas de la combinada.")
        if f.valor("tipo") == "Esquinera" and f.valor("con_viga"):
            f.widget(c2.number_input, "sy", "Distancia entre ejes en y [m]", min_value=1.0, step=0.1,
                     help="A la columna interior que recibe la segunda viga.")

    elif f.activo == "material":
        encabezado("Material", "medianeras")
        c1, c2 = st.columns(2)
        f.widget(c1.number_input, "fc", "f'c [MPa]", min_value=17.5, step=3.5,
                 help="Resistencia especificada a la compresión del concreto.")
        f.widget(c2.number_input, "fy", "fy [MPa]", min_value=280.0, step=10.0,
                 help="Resistencia a la fluencia del acero de refuerzo.")

    elif f.activo == "cargas":
        encabezado("Cargas de servicio", "medianeras")
        ayuda_m = "Positivo si lleva la carga hacia adentro del predio (hacia la columna 2 en la combinada)."
        for sufijo, titulo in (("", "Columna 1"), ("b", "Columna 2")) if combinada else (("", "Columna"),):
            st.markdown(f"**{titulo}**")
            c1, c2 = st.columns(2)
            f.widget(c1.number_input, f"PD{sufijo}", f"Carga muerta PD [kN], {titulo.lower()}", min_value=0.0, step=10.0,
                     help="Sin mayorar: se aplican 1.4D y 1.2D + 1.6L (NSR-10 B.2.4).")
            f.widget(c2.number_input, f"PL{sufijo}", f"Carga viva PL [kN], {titulo.lower()}", min_value=0.0, step=10.0)
            f.widget(c1.number_input, f"MxD{sufijo}", f"MxD [kN·m], {titulo.lower()}", help=ayuda_m)
            f.widget(c2.number_input, f"MxL{sufijo}", f"MxL [kN·m], {titulo.lower()}", help=ayuda_m)
            if not combinada:
                f.widget(c1.number_input, "MyD", "MyD [kN·m] (a lo largo del borde)")
                f.widget(c2.number_input, "MyL", "MyL [kN·m]")

# ---------------------------------------------------------------------------
# Cálculo
# ---------------------------------------------------------------------------
d = f.datos()
r = error = None
try:
    mat, op = Materiales(fc=d.fc, fy=d.fy), Opciones(
        Df=d.Df, relacion_LB=d.rel, asentamiento_max=d.s_max_mm / 1000 if d.s_max_mm > 0 else None)
    con_perfil = d.modo == MODOS[1]
    suelo = {"q_adm": None if con_perfil else d.q_adm, "FS": d.FS, "perfil": PerfilSuelo(
        estratos_desde_tabla(d.estratos), nivel_freatico=d.nf if d.hay_nf else None) if con_perfil else None}
    if combinada:
        r = disenar_combinada((Cargas(d.PD, d.PL, d.MxD, d.MxL), Cargas(d.PDb, d.PLb, d.MxDb, d.MxLb)),
                              (Columna(d.c1, d.c2), Columna(d.c1b, d.c2b)), d.sx, a1=d.a1, materiales=mat,
                              opciones=op, trapezoidal=d.trapezoidal, **suelo)
    else:
        r = disenar_medianera(Cargas(d.PD, d.PL, d.MxD, d.MxL, d.MyD, d.MyL), Columna(d.c1, d.c2),
                              posicion=d.tipo.lower(), separacion=(d.sx, d.sy) if d.con_viga else None,
                              seccion_viga=(d.bv, d.hv), materiales=mat, opciones=op, **suelo)
except ValueError as e:
    error = str(e)


# ---------------------------------------------------------------------------
# Dibujo: planta con las columnas, las vigas y las secciones críticas
# ---------------------------------------------------------------------------
def dibujar_planta():
    fig, ax = plt.subplots(figsize=(10, 3.8))
    if combinada:
        lx, ly, criticas = r.L, max(r.B, r.B2), r.punzonamiento
        columnas = [(x, 0.0, c) for x, c in zip(r.x, r.columnas)]
    else:
        lx, ly, criticas = r.B, r.L, [r.punzonamiento]
        x0 = (d.c1 - lx) / 2
        y0 = (d.c2 - ly) / 2 if d.tipo == "Esquinera" else 0.0
        columnas = [(x0, y0, r.columna)]
        for eje in r.vigas:
            largo, (px, py) = (d.sx, (x0, y0 - d.bv / 2)) if eje == "x" else (d.sy, (x0 - d.bv / 2, y0))
            ancho = (largo, d.bv) if eje == "x" else (d.bv, largo)
            ax.add_patch(Rectangle((px, py), *ancho, color="0.85", ec="0.5", lw=0.8))
            centro = (x0 + largo, y0) if eje == "x" else (x0, y0 + largo)
            columnas.append((*centro, r.columna))
        ax.axvline(-lx / 2, color="tab:brown", ls="-.", lw=1.2, label="Lindero")
        if d.tipo == "Esquinera":
            ax.axhline(-ly / 2, color="tab:brown", ls="-.", lw=1.2)
    y1, y2 = (r.B / 2, r.B2 / 2) if combinada else (ly / 2, ly / 2)
    ax.add_patch(Polygon([(-lx / 2, -y1), (lx / 2, -y2), (lx / 2, y2), (-lx / 2, y1)], fill=False, lw=2, zorder=3))
    for i, (x, y, c) in enumerate(columnas):
        ax.add_patch(Rectangle((x - c.c1 / 2, y - c.c2 / 2), c.c1, c.c2, color="0.35", zorder=4,
                               label="Columna" if i == 0 else None))
    for i, z in enumerate(z for z in criticas if z["lados"]):
        ax.add_patch(Rectangle((z["x"][0], z["y"][0]), z["x"][1] - z["x"][0], z["y"][1] - z["y"][0], fill=False, ls="--",
                               color="tab:red", zorder=5, label="Sección crítica de punzonamiento" if i == 0 else None))
    xs, ys = [x for x, _, _ in columnas] + [-lx / 2, lx / 2], [y for _, y, _ in columnas] + [-ly / 2, ly / 2]
    ax.set_xlim(min(xs) - 0.5, max(xs) + 0.5)
    ax.set_ylim(min(ys) - 0.4, max(ys) + 0.4)
    ax.set_aspect("equal")
    ax.set_xlabel("x [m]")
    ax.set_ylabel("y [m]")
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=8, frameon=False)
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


texto_B = r.texto_ancho if r is not None and combinada else f"{r.B:.2f}" if r is not None else ""

with f.dibujo:
    if r is None:
        st.warning(error)
    else:
        dibujar_planta()
        st.caption(f"B = {texto_B} m, L = {r.L:.2f} m, h = {r.h:.2f} m. "
                   + ("Cumple todas las verificaciones." if r.cumple else "No cumple alguna verificación."))


def texto_barras(b):
    return f"{b['n']} {b['barra']} cada {b['s'] * 100:.0f} cm"


# ---------------------------------------------------------------------------
# Cuadros de resultados
# ---------------------------------------------------------------------------
if f.activo in ("dimensionamiento", "viga", "despiece", "memoria"):
    with f.cuadro:
        if error is not None:
            st.error(error)
            st.stop()

        if f.activo == "dimensionamiento":
            encabezado("Dimensionamiento", "medianeras")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("B [m]", texto_B)
            m2.metric("L [m]", f"{r.L:.2f}")
            m3.metric("h [m]", f"{r.h:.2f}")
            m4.metric("Estado", "Cumple" if r.cumple else "No cumple")
            p = r.planta
            st.caption(f"Servicio: q_max = {p['q_max']:.1f} kPa (q_ef = {p['q_ef']:.1f} kPa), q_min = {p['q_min']:.1f} kPa"
                       + ("." if combinada else f"; reacción de la zapata {p['R']:.1f} kN con P = {p['P']:.1f} kN."))
            for linea in texto_geotecnia(r.geotecnia, r.asentamientos):
                st.caption(linea + ".")
            unidireccional = ([("Cortante a lo largo", r.cortante)] if combinada
                              else [("Cortante en x", r.cortante_x), ("Cortante en y", r.cortante_y)])
            mostrar_tabla([{"Chequeo": n, "Vu [kN]": c["Vu"], "phiVc [kN]": c["phiVc"], "Relación": c["relacion"]}
                           for n, c in unidireccional], {"Vu [kN]": 1, "phiVc [kN]": 1, "Relación": 2})
            filas = [{"Punzonamiento": f"Columna {i}", "Lados": z["lados"], "Vu [kN]": z["Vu"], "Mx [kN·m]": z["Mx"],
                      "My [kN·m]": z["My"], "vu [kPa]": z["vu"], "phi vn [kPa]": z["phi_vn"],
                      "Relación": z["relacion"]}
                     for i, z in enumerate(r.punzonamiento if combinada else [r.punzonamiento], 1) if z["lados"]]
            if filas:
                mostrar_tabla(filas, {"Vu [kN]": 1, "Mx [kN·m]": 1, "My [kN·m]": 1, "vu [kPa]": 0, "phi vn [kPa]": 0,
                                      "Relación": 2})
            for i, z in enumerate(r.punzonamiento if combinada else [r.punzonamiento], 1):
                if not z["lados"]:
                    st.caption(f"Punzonamiento de la columna {i}: {texto_punzonamiento(z)}.")
            for t in r.transferencia if combinada else [r.transferencia]:
                st.caption(texto_transferencia(t) + ".")
            for aviso in r.avisos:
                st.info(aviso)

        elif f.activo == "viga":
            encabezado("Diagramas a lo largo" if combinada else "Viga de contrapeso", "medianeras")
            if combinada:
                fig, ejes = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
                for nombre, (x, V, M) in r.diagramas.items():
                    xb = [xi + r.L / 2 for xi in x]
                    ejes[0].plot(xb, V, label=nombre)
                    ejes[1].plot(xb, M, label=nombre)
                ejes[0].set_ylabel("V [kN]")
                ejes[1].set_ylabel("M [kN·m] (+ abajo)")
                ejes[1].invert_yaxis()  # el momento se dibuja del lado de la tracción
                ejes[1].set_xlabel("Distancia al borde de la columna 1 [m]")
                for ax in ejes:
                    ax.axhline(0, color="0.3", lw=0.8)
                    ax.grid(alpha=0.3)
                ejes[0].legend(fontsize=8)
                fig.tight_layout()
                st.pyplot(fig)
                plt.close(fig)
            elif not r.vigas:
                st.info("Zapata sin viga de contrapeso (se cambia en Configuración).")
            else:
                mostrar_tabla([{"Viga": f"En {k}", "Excentricidad [m]": v["e"], "Descarga [kN]": v["descarga"], "Mu [kN·m]": v["Mu"], "Vu [kN]": v["Vu"], "As [mm²]": v["As"],
                                "Acero superior": f"{v['barras']['n']} {v['barras']['barra']}" if v["barras"] else "no cabe",
                                "Estribos": f"#3 cada {v['s'] * 100:.1f} cm", "Cumple": "sí" if v["cumple"] else "no"}
                               for k, v in r.vigas.items()],
                              {"Excentricidad [m]": 2, "Descarga [kN]": 1, "Mu [kN·m]": 1,
                               "Vu [kN]": 1, "As [mm²]": 0})
                st.caption("Descarga: lo que la viga le quita a la columna interior, con cargas de servicio.")

        elif f.activo == "despiece":
            encabezado("Refuerzo y cantidades", "medianeras")
            if combinada:
                partes = [("A lo largo, arriba", r.superior), ("A lo largo, abajo", r.inferior)]
                partes += [(f"A lo ancho, columna {i} ({t['franja']:.2f} m)", t) for i, t in enumerate(r.transversal, 1)]
                mostrar_tabla([{"Refuerzo": n, "Mu [kN·m]": x["Mu"], "As [mm²]": x["As"], "Barras": texto_barras(x["barras"])}
                               for n, x in partes], {"Mu [kN·m]": 1, "As [mm²]": 0})
            else:
                mostrar_tabla([{"Marca": x["marca"], "Cantidad": x["cantidad"], "Barra": x["barra"],
                                "Separación [cm]": b["s"] * 100, "Longitud [m]": x["longitud"], "Forma": x["forma"],
                                "Peso [kg]": x["peso"]} for x, b in zip(r.despiece, (r.refuerzo_x, r.refuerzo_y))],
                              {"Separación [cm]": 0, "Longitud [m]": 2, "Peso [kg]": 1})
            k1, k2, k3 = st.columns(3)
            k1.metric("Acero [kg]", f"{r.cantidades['acero_kg']:.1f}")
            k2.metric("Concreto [m³]", f"{r.cantidades['concreto_m3']:.2f}")
            k3.metric("Cuantía [kg/m³]", f"{r.cantidades['cuantia_kg_m3']:.1f}")
            if not combinada:
                st.caption("Solo de la zapata; la viga de contrapeso no está incluida.")

        else:
            encabezado("Memoria de cálculo", "medianeras")
            f.memoria(r.resumen(), "Memoria de cálculo de la zapata " + d.tipo.lower())

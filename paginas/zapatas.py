"""Módulo de zapatas aisladas: dimensionamiento, capacidad portante,
asentamientos y diseño estructural (NSR-10), con el marco de cuadros de
flujo_app.py (sin etapas)."""

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from matplotlib.patches import Rectangle

from ayuda_app import encabezado
from flujo_app import Cuadro, Flujo, Opcion
from geotecnia_nsr10.estructural.barras import BARRAS
from geotecnia_nsr10.estructural.columna import texto_transferencia
from geotecnia_nsr10.suelo import PerfilSuelo
from geotecnia_nsr10.superficiales import Cargas, Columna, Materiales, Opciones, ParametrosSuelo, disenar_zapata
from geotecnia_nsr10.superficiales import disenar_viga_amarre, plano_zapata, revisar_zapata, texto_amarre
from geotecnia_nsr10.superficiales.amarre import DIVISOR_LUZ
from unidades_app import boton_excel, convertir_tabla, metrica
from utilidades_app import (COLORES_ESTRATOS, COLUMNAS, config_estratos, dibujar_estratos, estratos_desde_tabla,
                            mostrar_tabla)

encabezado("Diseño de zapatas aisladas (NSR-10)", "zapatas", nivel="title")

MODO_Q_ADM = "Dada por el estudio de suelos"
MODO_HOMOGENEO = "Suelo homogéneo (c, phi, gamma)"
MODO_PERFIL = "Perfil de suelo con nivel freático"
TAREAS = ["Diseñar", "Revisar"]
MODOS = [MODO_Q_ADM, MODO_HOMOGENEO, MODO_PERFIL]

ESTRATOS_INICIALES = pd.DataFrame([
    ["Relleno", 1.0, 17.0, None, 0.0, 0.0, None, None, None, None, None, None],
    ["Arena", 9.0, 18.0, 20.0, 0.0, 30.0, 25000.0, None, None, None, None, None],
], columns=list(COLUMNAS))

VARIAS = pd.DataFrame([
    ["Z-1", 0.40, 0.40, 600.0, 300.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    ["Z-2", 0.40, 0.40, 450.0, 200.0, 30.0, 15.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    ["Z-3", 0.30, 0.50, 300.0, 120.0, 0.0, 0.0, 20.0, 10.0, 0.0, 0.0, 0.0],
], columns=["Zapata", "c1 [m]", "c2 [m]", "PD [kN]", "PL [kN]", "MxD [kN·m]", "MxL [kN·m]", "MyD [kN·m]", "MyL [kN·m]",
            "PE [kN]", "MxE [kN·m]", "MyE [kN·m]"])

CUADROS = [
    Cuadro("proyecto", "Proyecto", ":material/description:", 0),
    Cuadro("configuracion", "Configuración", ":material/settings:", 0),
    Cuadro("suelo", "Suelo", ":material/layers:", 1),
    Cuadro("agua", "Agua", ":material/water_drop:", 1),
    Cuadro("cimentacion", "Cimentación", ":material/foundation:", 2),
    Cuadro("geometria", "Columna", ":material/view_column:", 2),
    Cuadro("material", "Material", ":material/texture:", 2),
    Cuadro("cargas", "Cargas", ":material/download:", 3),
    Cuadro("capacidad", "Capacidad portante", ":material/bar_chart:", 4),
    Cuadro("asentamientos", "Asentamientos", ":material/south:", 4),
    Cuadro("dimensionamiento", "Dimensionamiento", ":material/square_foot:", 4),
    Cuadro("despiece", "Despiece y cantidades", ":material/table_chart:", 4),
    Cuadro("memoria", "Memoria de cálculo", ":material/article:", 5),
    Cuadro("amarre", "Viga de amarre", ":material/link:", 6),
    Cuadro("varias", "Varias zapatas", ":material/grid_view:", 6),
]
CONFIGURACION = [
    Opcion("tarea", "Tarea", st.selectbox, {
        "help": "Diseñar busca B, L, h y el refuerzo. Revisar usa los que se dan en el cuadro Cimentación y solo "
                "verifica."}, (TAREAS,)),
    Opcion("modo", "Presión admisible", st.selectbox, {
        "help": "Darla directamente (del estudio de suelos), o calcularla con la ecuación general de "
                "capacidad portante para un suelo homogéneo o para un perfil de estratos con nivel "
                "freático."}, (MODOS,)),
    Opcion("FS", "Factor de seguridad de la capacidad portante", st.number_input, {
        "min_value": 1.5, "step": 0.1,
        "help": "Sobre la capacidad última, cuando se calcula. NSR-10 Tabla H.4.7-1: 3.0 para carga muerta + "
                "carga viva normal."}),
    Opcion("contacto_pct", "Contacto mínimo con el suelo [%]", st.number_input, {
        "min_value": 50.0, "max_value": 100.0, "step": 5.0,
        "help": "100: la resultante de las cargas de servicio debe caer en el núcleo central (q_min >= 0). Con "
                "menos de 100 se acepta que parte de la base se despegue (excentricidad grande) si el área en "
                "contacto es al menos ese porcentaje; la presión máxima se calcula sin tracción en el suelo. Es "
                "un criterio del diseñador."}),
    Opcion("FS_sismo", "Factor de seguridad con sismo", st.number_input, {
        "min_value": 1.0, "step": 0.1,
        "help": "Sobre la capacidad última, cuando se calcula. NSR-10 Tabla H.4.7-1: 1.5 con el sismo de diseño."}),
    Opcion("contacto_sismo_pct", "Contacto mínimo con sismo [%]", st.number_input, {
        "min_value": 10.0, "max_value": 100.0, "step": 5.0,
        "help": "Parte de la base que debe seguir en contacto con el suelo en las combinaciones con sismo. Es un "
                "criterio del diseñador."}),
    Opcion("s_max_mm", "Asentamiento máximo [mm] (0 = no verificar)", st.number_input, {
        "min_value": 0.0, "step": 5.0, "help": "Asentamiento total admisible de la zapata (solo con perfil)."}),
    Opcion("ajustar_s", "Agrandar la zapata hasta cumplir el asentamiento", st.checkbox, {
        "help": "Solo al diseñar, con perfil y asentamiento máximo."}),
]

f = Flujo("zapatas", CUADROS, comun={
    "tarea": TAREAS[0], "ajustar_s": True, "B_dada": 2.05, "L_dada": 2.05, "h_dada": 0.45, "barra_x": "#4",
    "n_x": 13, "barra_y": "#4", "n_y": 13,
    "modo": MODO_Q_ADM, "FS": 3.0, "contacto_pct": 100.0, "s_max_mm": 25.0,
    "q_adm": 250.0, "c": 10.0, "phi": 28.0, "gamma": 18.0, "estratos": ESTRATOS_INICIALES,
    "hay_nf": True, "nf": 2.5,
    "Df": 1.5, "rel": 1.0, "c1": 0.40, "c2": 0.40, "fc": 21.0, "fy": 420.0,
    "PD": 600.0, "PL": 300.0, "MxD": 0.0, "MxL": 0.0, "MyD": 0.0, "MyL": 0.0, "varias": VARIAS,
    "PE": 0.0, "MxE": 0.0, "MyE": 0.0, "FS_sismo": 1.5, "contacto_sismo_pct": 50.0, "q_adm_sismo": None,
    "am_P": None, "am_Aa": 0.15, "am_luz": 5.0, "am_b": 0.30, "am_h": 0.30, "am_disipacion": "DMO", "am_F": 0.0,
})

# ---------------------------------------------------------------------------
# Cuadros de entrada
# ---------------------------------------------------------------------------
with f.cuadro:
    modo = f.valor("modo")
    if f.activo == "proyecto":
        encabezado("Proyecto", "uso")
        f.cuadro_proyecto()

    elif f.activo == "configuracion":
        encabezado("Configuración", "capacidad")
        f.cuadro_configuracion(CONFIGURACION, "Capacidad portante con la ecuación general (Meyerhof, factores "
                                              "de forma de De Beer y de profundidad de Hansen). Concreto según "
                                              "el Título C de la NSR-10.")

    elif f.activo == "suelo":
        encabezado("Suelo", "perfil" if modo == MODO_PERFIL else "capacidad")
        st.caption(f"Presión admisible: **{modo}** (se cambia en Configuración).")
        if modo == MODO_Q_ADM:
            f.widget(st.number_input, "q_adm", "q_adm [kPa]", min_value=10.0, step=10.0,
                     help="Presión admisible bruta recomendada por el estudio de suelos.")
            f.widget(st.number_input, "q_adm_sismo", "q_adm con sismo [kPa]", min_value=10.0, step=10.0,
                     placeholder="la misma q_adm",
                     help="La que dé el estudio de suelos para las combinaciones con sismo. Vacío: la misma q_adm.")
        elif modo == MODO_HOMOGENEO:
            c1, c2, c3 = st.columns(3)
            f.widget(c1.number_input, "c", "c [kPa]", min_value=0.0,
                     help="Cohesión del suelo de apoyo: c' en análisis drenado o su (con phi = 0) en arcillas "
                          "a corto plazo.")
            f.widget(c2.number_input, "phi", "phi [grados]", min_value=0.0, max_value=45.0,
                     help="Ángulo de fricción interna del suelo de apoyo.")
            f.widget(c3.number_input, "gamma", "gamma [kN/m3]", min_value=10.0, help="Peso unitario del suelo.")
        else:
            st.caption("Estratos de arriba hacia abajo. gamma se usa sobre el nivel freático y gamma_sat debajo "
                       "de él; si gamma_sat queda vacío se usa gamma. El perfil debe llegar al menos hasta "
                       "Df + B. Para asentamientos: E en los estratos dentro de 2B a 4B bajo la base "
                       "(inmediato) y Cc, e0 (y Cr, OCR si es sobreconsolidado) en los estratos compresibles.")
            f.tabla("estratos", num_rows="dynamic", hide_index=True, width="stretch",
                    column_config=config_estratos(ESTRATOS_INICIALES))

    elif f.activo == "agua":
        encabezado("Agua", "perfil")
        if modo != MODO_PERFIL:
            st.info("El nivel freático solo se usa con el perfil de suelo (Configuración).")
        elif f.widget(st.checkbox, "hay_nf", "Hay nivel freático", help="Si no se marca, se supone profundo."):
            f.widget(st.number_input, "nf", "Profundidad del nivel freático [m]", min_value=0.0, step=0.1,
                     help="Desde la superficie del terreno.")

    elif f.activo == "cimentacion":
        encabezado("Cimentación", "zapatas")
        c1, c2 = st.columns(2)
        f.widget(c1.number_input, "Df", "Profundidad de desplante Df [m]", min_value=0.5, step=0.1,
                 help="De la superficie del terreno a la base de la zapata.")
        if f.valor("tarea") == "Diseñar":
            f.widget(c2.number_input, "rel", "Relación L/B deseada", min_value=1.0, max_value=3.0, step=0.1,
                     help="Proporción de la planta: 1 es una zapata cuadrada. B y L los calcula el programa.")
        else:
            c1, c2, c3 = st.columns(3)
            f.widget(c1.number_input, "B_dada", "B (dirección x) [m]", min_value=0.3, max_value=10.0, step=0.05)
            f.widget(c2.number_input, "L_dada", "L (dirección y) [m]", min_value=0.3, max_value=10.0, step=0.05)
            f.widget(c3.number_input, "h_dada", "h [m]", min_value=0.2, max_value=3.0, step=0.05,
                     help="Altura total de la zapata.")
            for eje, lado in (("x", "B"), ("y", "L")):
                c1, c2 = st.columns(2)
                f.widget(c1.selectbox, f"barra_{eje}", f"Barras paralelas a {lado}", list(BARRAS))
                f.widget(c2.number_input, f"n_{eje}", f"Cantidad de barras paralelas a {lado}", min_value=2,
                         max_value=200, step=1)

    elif f.activo == "geometria":
        encabezado("Columna", "zapatas")
        c1, c2 = st.columns(2)
        f.widget(c1.number_input, "c1", "c1 (dirección x) [m]", min_value=0.15, step=0.05,
                 help="Lado de la columna paralelo a B (dirección x).")
        f.widget(c2.number_input, "c2", "c2 (dirección y) [m]", min_value=0.15, step=0.05,
                 help="Lado de la columna paralelo a L (dirección y).")

    elif f.activo == "material":
        encabezado("Material", "zapatas")
        c1, c2 = st.columns(2)
        f.widget(c1.number_input, "fc", "f'c [MPa]", min_value=17.5, step=3.5,
                 help="Resistencia especificada a la compresión del concreto.")
        f.widget(c2.number_input, "fy", "fy [MPa]", min_value=280.0, step=10.0,
                 help="Resistencia a la fluencia del acero de refuerzo.")

    elif f.activo == "cargas":
        encabezado("Cargas de servicio", "zapatas")
        c1, c2 = st.columns(2)
        f.widget(c1.number_input, "PD", "Carga muerta PD [kN]", min_value=0.0, step=10.0,
                 help="Carga muerta de servicio de la columna, sin mayorar. La aplicación aplica las "
                      "combinaciones 1.4D y 1.2D + 1.6L (NSR-10 B.2.4).")
        f.widget(c2.number_input, "PL", "Carga viva PL [kN]", min_value=0.0, step=10.0,
                 help="Carga viva de servicio de la columna, sin mayorar.")
        f.widget(c1.number_input, "MxD", "MxD [kN·m] (excentricidad en x)",
                 help="Momento de carga muerta que produce excentricidad en x: ex = Mx / P.")
        f.widget(c2.number_input, "MxL", "MxL [kN·m]", help="Momento de carga viva en la dirección x.")
        f.widget(c1.number_input, "MyD", "MyD [kN·m] (excentricidad en y)",
                 help="Momento de carga muerta que produce excentricidad en y: ey = My / P.")
        f.widget(c2.number_input, "MyL", "MyL [kN·m]", help="Momento de carga viva en la dirección y.")
        st.markdown("**Sismo E**")
        st.caption("Fuerzas sísmicas reducidas de diseño (ya divididas por R), en la base de la zapata: el momento incluye "
                   "el cortante por la altura de la zapata. Se revisan los dos sentidos. En cero, no se revisa el sismo.")
        c1, c2, c3 = st.columns(3)
        f.widget(c1.number_input, "PE", "PE [kN]", step=10.0, help="Carga axial de sismo en la columna.")
        f.widget(c2.number_input, "MxE", "MxE [kN·m]", step=10.0, help="Momento de sismo que produce excentricidad en x.")
        f.widget(c3.number_input, "MyE", "MyE [kN·m]", step=10.0, help="Momento de sismo que produce excentricidad en y.")

    elif f.activo == "amarre":
        encabezado("Viga de amarre", "zapatas")
        st.caption("Une dos zapatas y resiste, en tracción y en compresión, 0.25 Aa veces la mayor de sus cargas "
                   "(A.3.6.4.2). Usa el f'c y el fy del cuadro Material.")
        c1, c2, c3 = st.columns(3)
        f.widget(c1.number_input, "am_P", "Mayor carga vertical P [kN]", min_value=1.0, step=10.0,
                 placeholder=f"PD + PL = {f.valor('PD') + f.valor('PL'):g} kN",
                 help="Carga vertical total de la zapata más cargada de las dos que une. Vacío: PD + PL de esta zapata.")
        f.widget(c2.number_input, "am_Aa", "Aa", min_value=0.05, max_value=0.50, step=0.05,
                 help="Aceleración horizontal pico efectiva del sitio (NSR-10 A.2.2).")
        f.widget(c3.selectbox, "am_disipacion", "Capacidad de disipación", list(DIVISOR_LUZ),
                 help="De la estructura. Fija la dimensión mínima: luz/40 (DMI), luz/30 (DMO) o luz/20 (DES).")
        f.widget(c1.number_input, "am_luz", "Luz entre ejes [m]", min_value=1.0, step=0.5)
        f.widget(c2.number_input, "am_b", "Ancho b [m]", min_value=0.20, step=0.05)
        f.widget(c3.number_input, "am_h", "Altura h [m]", min_value=0.20, step=0.05)
        f.widget(c1.number_input, "am_F", "Fuerza adicional [kN]", min_value=0.0, step=10.0,
                 help="Fuerza axial que la superestructura le transmite a la viga.")

    elif f.activo == "varias":
        encabezado("Varias zapatas", "zapatas")
        st.caption("Cada fila se diseña con el suelo, la cimentación, los materiales y la configuración de los otros cuadros. "
                   "Las cargas son de servicio.")
        f.tabla("varias", num_rows="dynamic", hide_index=True, width="stretch", column_config={
            "c1 [m]": st.column_config.NumberColumn(min_value=0.15, step=0.05, format="%.2f"),
            "c2 [m]": st.column_config.NumberColumn(min_value=0.15, step=0.05, format="%.2f"),
            "PD [kN]": st.column_config.NumberColumn(min_value=0.0, step=10.0),
            "PL [kN]": st.column_config.NumberColumn(min_value=0.0, step=10.0)})

# ---------------------------------------------------------------------------
# Cálculo
# ---------------------------------------------------------------------------
d = f.datos()
nf = d.nf if d.hay_nf else None
perfil = r = error = datos = None
try:
    q_adm = d.q_adm if d.modo == MODO_Q_ADM else None
    suelo = ParametrosSuelo(c=d.c, phi=d.phi, gamma=d.gamma, FS=d.FS) if d.modo == MODO_HOMOGENEO else None
    if d.modo == MODO_PERFIL:
        perfil = PerfilSuelo(estratos_desde_tabla(d.estratos), nivel_freatico=nf)
    datos = dict(
        q_adm=q_adm, suelo=suelo, perfil=perfil, FS=d.FS,
        materiales=Materiales(fc=d.fc, fy=d.fy),
        opciones=Opciones(ajustar_asentamiento=d.ajustar_s, Df=d.Df, relacion_LB=d.rel,
                          asentamiento_max=d.s_max_mm / 1000 if d.s_max_mm > 0 else None,
                          contacto_min=d.contacto_pct / 100 if d.contacto_pct < 100 else None,
                          FS_sismo=d.FS_sismo, q_adm_sismo=d.q_adm_sismo, contacto_min_sismo=d.contacto_sismo_pct / 100),
    )
    cargas, columna = Cargas(d.PD, d.PL, d.MxD, d.MxL, d.MyD, d.MyL, d.PE, d.MxE, d.MyE), Columna(d.c1, d.c2)
    if d.tarea == "Diseñar":
        r = disenar_zapata(cargas, columna, **datos)
    else:
        r = revisar_zapata(cargas, columna, d.B_dada, d.L_dada, d.h_dada, (d.barra_x, int(d.n_x)),
                           (d.barra_y, int(d.n_y)), **datos)
except ValueError as e:
    error = str(e)


# ---------------------------------------------------------------------------
# Dibujo: corte de la zapata en el terreno
# ---------------------------------------------------------------------------
def dibujar_corte():
    B = r.B if r else 1.5
    h = r.h if r else 0.4
    Df = d.Df
    z_max = Df + 1.5 * B
    arriba = 0.35 * z_max
    ancho = (10 / 3.0) * (z_max + arriba)
    fig, ax = plt.subplots(figsize=(10, 3.0))
    if perfil is not None:
        dibujar_estratos(ax, perfil.estratos, -ancho / 2, ancho / 2, z_max, nf)
    else:
        ax.add_patch(Rectangle((-ancho / 2, -z_max), ancho, z_max, color=COLORES_ESTRATOS[1], ec="0.5", lw=0.5))
    ax.plot([-ancho / 2, ancho / 2], [0, 0], color="0.3", lw=1.2)
    # zapata, columna y carga
    ax.add_patch(Rectangle((-B / 2, -Df), B, h, color="0.75", ec="0.2", lw=1.2, hatch="//", zorder=3))
    ax.add_patch(Rectangle((-d.c1 / 2, -Df + h), d.c1, Df - h + 0.25 * arriba, color="0.65", ec="0.2", lw=1.2,
                           zorder=3))
    P = d.PD + d.PL
    ax.annotate("", (0, 0.3 * arriba), (0, 0.95 * arriba),
                arrowprops={"arrowstyle": "-|>", "color": "tab:red", "lw": 1.5})
    ax.text(0.03 * ancho, 0.7 * arriba, f"P = {P:g} kN", color="tab:red", fontsize=8, va="center")
    # cotas
    ax.annotate("", (-B / 2, -Df - 0.12 * z_max), (B / 2, -Df - 0.12 * z_max),
                arrowprops={"arrowstyle": "<->", "color": "tab:green", "lw": 1})
    ax.text(0, -Df - 0.14 * z_max, f"B = {B:.2f} m" if r else "B por calcular", ha="center", va="top",
            fontsize=8, color="tab:green")
    xc = -B / 2 - 0.08 * ancho
    ax.annotate("", (xc, 0), (xc, -Df), arrowprops={"arrowstyle": "<->", "color": "tab:green", "lw": 1})
    ax.text(xc - 0.01 * ancho, -Df / 2, f"Df = {Df:g} m", ha="right", va="center", fontsize=8, color="tab:green")
    ax.set_xlim(-ancho / 2, ancho / 2)
    ax.set_ylim(-z_max, arriba)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.tight_layout(pad=0.2)
    st.pyplot(fig)
    plt.close(fig)


with f.dibujo:
    try:
        dibujar_corte()
    except ValueError as e:
        st.warning(f"No se puede dibujar el modelo: {e}")
    if r is not None:
        st.caption(f"B = {r.B:.2f} m, L = {r.L:.2f} m, h = {r.h:.2f} m. "
                   + ("Cumple todas las verificaciones." if r.cumple else "No cumple alguna verificación."))


def dibujar_esfuerzos(perfil: PerfilSuelo, Df: float, B: float):
    """Diagrama de esfuerzos verticales in situ con la zona de falla Df a Df + B."""
    fig, ax = plt.subplots(figsize=(8, 4.5))
    zs = sorted(set(perfil.profundidades_clave()) | {Df, min(Df + B, perfil.profundidad_total)})
    filas = perfil.tabla_esfuerzos(zs)
    ax.axhspan(Df, Df + B, color="tab:orange", alpha=0.12)
    ax.plot([x["sigma"] for x in filas], zs, label="sigma (total)", color="0.3")
    ax.plot([x["u"] for x in filas], zs, label="u (poros)", color="tab:blue")
    ax.plot([x["sigma_ef"] for x in filas], zs, label="sigma' (efectivo)", color="tab:red", lw=2)
    if perfil.nivel_freatico is not None and perfil.nivel_freatico <= perfil.profundidad_total:
        ax.axhline(perfil.nivel_freatico, color="tab:blue", ls="--", lw=1)
    ax.set_ylim(perfil.profundidad_total, 0)
    ax.set_xlim(left=0)
    ax.set_xlabel("Esfuerzo vertical [kPa]")
    ax.set_ylabel("Profundidad z [m]")
    ax.grid(alpha=0.3)
    ax.set_title("Esfuerzos in situ (zona sombreada: Df a Df + B)", fontsize=10)
    ax.legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    return fig


def tabla_despiece(r) -> pd.DataFrame:
    return pd.DataFrame([{"Marca": x["marca"], "Cantidad": x["cantidad"], "Barra": x["barra"], "Longitud [m]": x["longitud"],
                          "Forma": x["forma"], "Peso [kg]": x["peso"]} for x in r.despiece])


if f.activo == "amarre":
    with f.cuadro:
        try:
            viga = disenar_viga_amarre(d.am_P or d.PD + d.PL, d.am_Aa, d.am_luz, d.am_b, d.am_h, d.am_disipacion,
                                       Materiales(fc=d.fc, fy=d.fy), d.am_F)
        except ValueError as e:
            st.error(str(e))
        else:
            k1, k2, k3, k4 = st.columns(4)
            metrica(k1, "Fuerza axial [kN]", f"{viga['F']:.1f}")
            k2.metric("Refuerzo", f"{viga['n']} {viga['barra']}")
            k3.metric("Estribos", f"#3 c/{viga['s_estribos'] * 100:.0f} cm")
            k4.metric("Estado", "Cumple" if viga["cumple"] else "No cumple")
            f.memoria(texto_amarre(viga), "Memoria de cálculo de la viga de amarre")

if f.activo == "varias":
    resumen, despieces = [], []
    for n, fila in enumerate(d.varias.to_dict("records"), 1):
        nombre = fila.pop("Zapata")
        nombre = str(nombre) if pd.notna(nombre) else f"Zapata {n}"
        c1, c2, *valores = (0.0 if pd.isna(v) else v for v in fila.values())
        try:
            if datos is None:  # el perfil de suelo tiene un error
                raise ValueError(error)
            if c1 <= 0 or c2 <= 0:
                raise ValueError("Faltan las dimensiones de la columna")
            z = disenar_zapata(Cargas(*valores), Columna(c1, c2), **datos)
        except ValueError as e:
            resumen.append({"Zapata": nombre, "Estado": str(e)})
            continue
        fila = {"Zapata": nombre, "Estado": "Cumple" if z.cumple else "No cumple", "B [m]": z.B, "L [m]": z.L, "h [m]": z.h,
                "q_max [kPa]": z.planta["q_max"], "q_ef [kPa]": z.planta["q_ef"], "Punzonamiento": z.punzonamiento["relacion"],
                "Cortante": max(z.cortante_x["relacion"], z.cortante_y["relacion"])}
        if z.asentamientos:
            fila["Asentamiento [mm]"] = z.asentamientos["total"] * 1000
        for eje, rf in (("x", z.refuerzo_x), ("y", z.refuerzo_y)):
            fila[f"Refuerzo {eje}"] = f"{rf['n']} {rf['barra']} c/{rf['s'] * 100:.0f} cm"
        resumen.append({**fila, "Acero [kg]": z.cantidades["acero_kg"], "Concreto [m³]": z.cantidades["concreto_m3"]})
        tabla = tabla_despiece(z)
        tabla.insert(0, "Zapata", nombre)
        despieces.append(tabla)
    with f.cuadro:
        if resumen:
            resumen = pd.DataFrame(resumen)
            mostrar_tabla(resumen, {"q_max [kPa]": 1, "q_ef [kPa]": 1, "Acero [kg]": 1})
            if despieces:
                k1, k2 = st.columns(2)
                k1.metric("Acero total [kg]", f"{resumen['Acero [kg]'].sum():,.1f}")
                k2.metric("Concreto total [m³]", f"{resumen['Concreto [m³]'].sum():,.2f}")
                boton_excel({"Cargas": convertir_tabla(d.varias)[0], "Zapatas": convertir_tabla(resumen)[0],
                             "Despiece": pd.concat(despieces)}, "zapatas.xlsx", d.proyecto_autor, "zapatas_varias_xlsx")

# ---------------------------------------------------------------------------
# Cuadros de resultados
# ---------------------------------------------------------------------------
RESULTADOS = ("capacidad", "asentamientos", "dimensionamiento", "despiece", "memoria")
if f.activo in RESULTADOS:
    with f.cuadro:
        if error is not None:
            st.error(error)
            st.stop()

        if f.activo == "capacidad":
            encabezado("Capacidad portante", "capacidad")
            if not r.geotecnia:
                st.info(f"Presión admisible dada por el estudio de suelos: q_adm = {d.q_adm:g} kPa. Para "
                        "calcularla, cambie la presión admisible en Configuración.")
            else:
                g = r.geotecnia
                m1, m2, m3, m4 = st.columns(4)
                metrica(m1, "Sobrecarga q [kPa]", f"{g['q']:.1f}")
                metrica(m2, "gamma_eq [kN/m³]", f"{g['gamma_eq']:.2f}")
                metrica(m3, "q_ult [kPa]", f"{g['qu']:.1f}")
                metrica(m4, f"q_adm [kPa] (FS = {g['FS']:g})", f"{g['q_adm']:.1f}")
                if "caso_nf" in g:
                    st.info(f"Estrato de apoyo: {g['estrato'] or 'sin nombre'}. Nivel freático: {g['caso_nf']}.")
                for aviso in g.get("avisos", []):
                    st.warning(aviso)
                if perfil is not None:
                    fig = dibujar_esfuerzos(perfil, d.Df, min(r.B, r.L))
                    st.pyplot(fig)
                    plt.close(fig)

        elif f.activo == "asentamientos":
            encabezado("Asentamientos", "asentamientos")
            if not r.asentamientos:
                st.info("Los asentamientos se calculan con el perfil de suelo (Configuración), con E en los "
                        "estratos bajo la base o Cc y e0 en los compresibles.")
            else:
                a = r.asentamientos
                s1, s2, s3, s4 = st.columns(4)
                metrica(s1, "Presión de servicio [kPa]", f"{a['q']:.1f}")
                s2.metric("Inmediato [mm]", f"{a['Se'] * 1000:.1f}" if a["Se"] is not None else "-")
                s3.metric("Consolidación [mm]", f"{a['Sc'] * 1000:.1f}" if a["Sc"] is not None else "-")
                estado = "" if a["cumple"] is None else (" (cumple)" if a["cumple"] else " (no cumple)")
                s4.metric("Total [mm]" + estado, f"{a['total'] * 1000:.1f}")
            for aviso in r.avisos:
                if aviso.startswith(("Asentamiento", "El asentamiento")):
                    st.warning(aviso)

        elif f.activo == "dimensionamiento":
            encabezado("Dimensionamiento", "zapatas")
            col_a, col_b, col_c, col_d = st.columns(4)
            col_a.metric("B [m]", f"{r.B:.2f}")
            col_b.metric("L [m]", f"{r.L:.2f}")
            col_c.metric("h [m]", f"{r.h:.2f}")
            col_d.metric("Estado", "Cumple" if r.cumple else "No cumple")
            p = r.planta
            st.caption(f"Servicio: q_max = {p['q_max']:.1f} kPa (q_ef = {p['q_ef']:.1f} kPa), "
                       f"q_min = {p['q_min']:.1f} kPa"
                       + (f"; contacto parcial en el {100 * p['contacto']:.0f} % del área." if p["contacto"] < 1
                          else "; toda la base en contacto."))
            izq, der = st.columns([1, 1])
            with izq:
                fig, ax = plt.subplots(figsize=(5, 5))
                ax.add_patch(Rectangle((-r.B / 2, -r.L / 2), r.B, r.L, fill=False, lw=2))
                b1, b2 = d.c1 + r.d, d.c2 + r.d
                ax.add_patch(Rectangle((-b1 / 2, -b2 / 2), b1, b2, fill=False, ls="--", color="tab:red",
                                       label="Perímetro crítico de punzonamiento"))
                ax.add_patch(Rectangle((-d.c1 / 2, -d.c2 / 2), d.c1, d.c2, color="0.4", label="Columna"))
                ax.set_xlim(-r.B / 2 - 0.2, r.B / 2 + 0.2)
                ax.set_ylim(-r.L / 2 - 0.2, r.L / 2 + 0.2)
                ax.set_aspect("equal")
                ax.set_xlabel("x [m]")
                ax.set_ylabel("y [m]")
                ax.set_title("Vista en planta")
                ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, fontsize=8, frameon=False)
                st.pyplot(fig)
                plt.close(fig)
            with der:
                st.markdown("**Chequeos**")
                mostrar_tabla([{"Chequeo": nombre, "Vu [kN]": c["Vu"], "phiVc [kN]": c["phiVc"],
                                "Vu/phiVc": c["relacion"]}
                               for nombre, c in (("Punzonamiento", r.punzonamiento), ("Cortante en x", r.cortante_x),
                                                 ("Cortante en y", r.cortante_y))],
                              {"Vu [kN]": 1, "phiVc [kN]": 1, "Vu/phiVc": 2})
                st.markdown("**Refuerzo**")
                for nombre, rf in (("Paralelo a B (x)", r.refuerzo_x), ("Paralelo a L (y)", r.refuerzo_y)):
                    st.write(f"{nombre}: {rf['n']} barras {rf['barra']} cada {rf['s'] * 100:.0f} cm")
                if d.tarea == "Revisar":
                    mostrar_tabla([{"Flexión": n, "As dado [mm²]": rf["As_prov"], "As necesario [mm²]": fl["As"],
                                    "Cumple": "sí" if fl["cumple"] else "no"}
                                   for n, rf, fl in (("x", r.refuerzo_x, r.flexion_x), ("y", r.refuerzo_y, r.flexion_y))],
                                  {"As dado [mm²]": 0, "As necesario [mm²]": 0})
                    if not r.planta["cumple"]:
                        st.error("La presión de servicio, el contacto con el suelo o la altura mínima no cumple.")
            st.caption(texto_transferencia(r.transferencia) + ".")
            if r.sismo:
                st.markdown("**Suelo con sismo (A.3.7.2 b)**")
                mostrar_tabla([{"Combinación": x["combinacion"], "N [kN]": x["N"], "q_max [kPa]": x["q_max"],
                                "q_adm [kPa]": r.sismo["q_adm"], "Contacto [%]": 100 * x["contacto"],
                                "Cumple": "sí" if x["cumple"] else "no"} for x in r.sismo["filas"]],
                              {"N [kN]": 1, "q_max [kPa]": 1, "q_adm [kPa]": 1, "Contacto [%]": 0})
                for aviso in r.avisos:
                    if "sismo" in aviso or "sísmico" in aviso:
                        st.warning(aviso)
            else:
                st.caption("Sin cargas de sismo: la zapata no tiene verificación sísmica.")

        elif f.activo == "despiece":
            encabezado("Despiece y cantidades", "zapatas")
            mostrar_tabla(tabla_despiece(r), {"Peso [kg]": 1})
            k1, k2, k3 = st.columns(3)
            k1.metric("Acero [kg]", f"{r.cantidades['acero_kg']:.1f}")
            k2.metric("Concreto [m³]", f"{r.cantidades['concreto_m3']:.2f}")
            k3.metric("Cuantía [kg/m³]", f"{r.cantidades['cuantia_kg_m3']:.1f}")

            boton_excel({"Despiece": tabla_despiece(r)}, "despiece_zapata.xlsx", d.proyecto_autor, "zapatas_despiece_xlsx")
            try:
                plano = plano_zapata(r, columna, datos["materiales"], datos["opciones"], d.proyecto_nombre, d.proyecto_autor)
            except ImportError:
                st.caption("Para descargar el plano instale ezdxf (pip install ezdxf).")
            else:
                st.download_button("Descargar plano DXF", plano, "plano_zapata.dxf", "image/vnd.dxf",
                                   icon=":material/architecture:", key="zapatas_plano_dxf",
                                   help="Planta, corte, refuerzo y cartilla en una hoja A3, para AutoCAD. El proyecto y el "
                                        "autor del rótulo son los del cuadro Proyecto.")

        else:
            encabezado("Memoria de cálculo", "zapatas")
            f.memoria(r.resumen(), "Memoria de cálculo de la zapata")

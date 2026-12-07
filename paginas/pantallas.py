"""Módulo de pantallas: tablestaca en arena o arcilla, en voladizo o anclada con
soporte libre (Das), con el marco de cuadros de flujo_app.py (sin etapas)."""

import matplotlib.pyplot as plt
import streamlit as st

from ayuda_app import encabezado
from flujo_app import Cuadro, Flujo, Opcion
from geotecnia_nsr10.pantallas import (Tablestaca, analizar_tablestaca, disenar_tirante, estabilidad_general,
                                       reduccion_rowe, sifonamiento)
from unidades_app import metrica
from utilidades_app import mostrar_tabla

encabezado("Pantallas (tablestacas)", "pantallas", nivel="title")

CUADROS = [
    Cuadro("proyecto", "Proyecto", ":material/description:", 0),
    Cuadro("configuracion", "Configuración", ":material/settings:", 0),
    Cuadro("geometria", "Geometría", ":material/straighten:", 1),
    Cuadro("suelo", "Suelo", ":material/layers:", 2),
    Cuadro("agua", "Agua", ":material/water_drop:", 2),
    Cuadro("ancla", "Ancla", ":material/anchor:", 3),
    Cuadro("analisis", "Análisis", ":material/bar_chart:", 4),
    Cuadro("verificaciones", "Verificaciones", ":material/fact_check:", 4),
    Cuadro("memoria", "Memoria de cálculo", ":material/article:", 5),
]
CONFIGURACION = [
    Opcion("FS_Kp", "Factor de seguridad sobre Kp, o sobre c en arcilla", st.number_input, {
        "min_value": 1.0, "max_value": 2.5, "step": 0.1,
        "help": "Kp de diseño = Kp / FS. Das sugiere 1.5 a 2; si se usa, no hace falta aumentar la "
                "profundidad teórica."}),
    Opcion("aumento", "Aumento de la profundidad teórica [%]", st.number_input, {
        "min_value": 0.0, "max_value": 60.0, "step": 5.0,
        "help": "Das: 20 a 30 % en voladizo y 30 a 40 % en pantallas ancladas (con FS = 1); en voladizo en arcilla, "
                "40 a 60 %."}),
    Opcion("sigma_adm", "Esfuerzo admisible del acero [MPa]", st.number_input, {
        "min_value": 50.0, "max_value": 400.0, "step": 5.0,
        "help": "Para el módulo de sección requerido S = Mmax / sigma_adm."}),
]

f = Flujo("pantallas", CUADROS, comun={
    "FS_Kp": 1.0, "aumento": 30.0, "sigma_adm": 172.0,
    "H": 5.0, "gamma": 15.9, "gamma_sat": 19.33, "phi": 32.0, "hay_nf": True, "nf": 2.0,
    "anclada": False, "l1": 1.0, "sep": 2.5, "inc": 15.0, "diam": 0.15, "FS_t": 2.0, "inyectado": True,
    "h_agua": 0.0, "arcilla": False, "c": 50.0, "S": 1667.0, "I": 25590.0, "E": 207.0, "densidad": "suelta",
    "FS_general": 1.5, "FS_sif": 1.5,
})

with f.cuadro:
    if f.activo == "proyecto":
        encabezado("Proyecto", "uso")
        f.cuadro_proyecto()

    elif f.activo == "configuracion":
        encabezado("Configuración", "pantallas")
        f.cuadro_configuracion(CONFIGURACION, "Método del diagrama de presión neta de Das, arena con "
                                              "Rankine; anclada: soporte libre.")

    elif f.activo == "geometria":
        encabezado("Geometría", "pantallas")
        f.widget(st.number_input, "H", "Altura libre L1 + L2 [m]", min_value=1.0, max_value=20.0, step=0.5,
                 help="Desde la corona de la pantalla hasta el fondo de la excavación (nivel de dragado).")

    elif f.activo == "suelo":
        encabezado("Suelo", "pantallas")
        c1, c2, c3 = st.columns(3)
        f.widget(c1.number_input, "gamma", "gamma [kN/m3]", min_value=10.0, max_value=25.0, step=0.1,
                 help="Peso unitario sobre el nivel freático.")
        f.widget(c2.number_input, "gamma_sat", "gamma_sat [kN/m3]", min_value=10.0, max_value=25.0, step=0.1,
                 help="Peso unitario saturado, bajo el nivel freático.")
        f.widget(c3.number_input, "phi", "phi' [°]", min_value=20.0, max_value=45.0, step=0.5,
                 help="De la arena (c' = 0).")
        if f.widget(st.checkbox, "arcilla", "Arcilla bajo el fondo de la excavación",
                    help="Sin marcar: la misma arena arriba y abajo del fondo."):
            f.widget(st.number_input, "c", "Cohesión no drenada c [kPa]", min_value=5.0, max_value=400.0, step=5.0,
                     help="Arcilla saturada con phi = 0. La pantalla solo tiene equilibrio si 4c es mayor que la carga a "
                          "nivel del fondo.")

    elif f.activo == "agua":
        encabezado("Agua", "pantallas")
        if f.widget(st.checkbox, "hay_nf", "Hay nivel freático"):
            f.widget(st.number_input, "nf", "Profundidad del nivel freático L1 [m]", min_value=0.0,
                     max_value=20.0, step=0.5, help="Desde la corona; debe estar sobre el fondo de la excavación.")
            f.widget(st.number_input, "h_agua", "Diferencia de nivel del agua [m]", min_value=0.0, max_value=20.0,
                     step=0.5, help="Cuánto más baja está el agua del lado de la excavación, si se bombea. Cero: al mismo "
                                    "nivel a los dos lados, y su presión se cancela.")

    elif f.activo == "ancla":
        encabezado("Ancla", "pantallas")
        if f.widget(st.checkbox, "anclada", "Pantalla anclada (soporte libre)",
                    help="Sin marcar: pantalla en voladizo."):
            f.widget(st.number_input, "l1", "Profundidad del ancla l1 [m]", min_value=0.0, max_value=20.0,
                     step=0.25, help="Desde la corona; debe estar sobre el nivel freático.")
            st.markdown("**Tirante inyectado**")
            c1, c2, c3 = st.columns(3)
            f.widget(c1.number_input, "sep", "Separación horizontal [m]", min_value=0.5, max_value=6.0, step=0.25)
            f.widget(c2.number_input, "inc", "Inclinación [°]", min_value=0.0, max_value=45.0, step=1.0,
                     help="Hacia abajo, respecto a la horizontal.")
            f.widget(c3.number_input, "diam", "Diámetro del bulbo [m]", min_value=0.08, max_value=0.60, step=0.01)
            f.widget(c1.number_input, "FS_t", "FS al arrancamiento", min_value=1.0, max_value=4.0, step=0.1,
                     help="Sobre la resistencia del bulbo. Lo fija el diseñador; se confirma con pruebas de carga.")
            f.widget(c2.checkbox, "inyectado", "Inyección a presión",
                     help="Con presión se usa K0 en el bulbo; sin presión, Ka (límite inferior de Das).")

# ---------------------------------------------------------------------------
d = f.datos()
error = r = None
try:
    L1 = d.nf if d.hay_nf else d.H
    if d.hay_nf and L1 > d.H:
        raise ValueError("El nivel freático está debajo del fondo de la excavación: desmarque el nivel "
                         "freático o súbalo.")
    t = Tablestaca(L1, d.H - L1, d.gamma, d.phi, d.gamma_sat if d.hay_nf else None,
                   ancla=d.l1 if d.anclada else None, FS_Kp=d.FS_Kp, aumento=d.aumento / 100,
                   nivel_freatico=d.hay_nf, sigma_adm=d.sigma_adm * 1000,
                   c=d.c if d.arcilla else None, h_agua=d.h_agua if d.hay_nf else 0.0)
    r = analizar_tablestaca(t)
except ValueError as e:
    error = str(e)


@st.cache_data(show_spinner="Buscando el círculo crítico...")
def _general(clave: str, _r) -> dict:
    g = estabilidad_general(_r)
    return {"FS": g["FS"], "circulo": g["circulo"]}


def verificaciones() -> list[dict]:
    """Filas de la tabla de verificaciones (sin el tirante)."""
    g = _general(repr(t), r)
    c = g["circulo"]
    filas = [{"Verificación": "Estabilidad general (Tabla H.6.9-1)", "FS": g["FS"], "Mínimo": d.FS_general,
              "Detalle": f"círculo con centro ({c.xc:.1f}, {c.yc:.1f}) m desde el fondo y R = {c.R:.1f} m"}]
    rowe = reduccion_rowe(r, d.I * 1e-8, d.E * 1000, d.densidad) if d.anclada else {"factor": 1.0, "M": r.M_max}
    detalle = f"M = {rowe['M']:.1f} kN·m/m"
    if d.anclada:
        detalle += f", {rowe['factor']:.2f} del teórico por la flexibilidad (Rowe, log ρ = {rowe['log_rho']:.2f})"
    filas.append({"Verificación": "Flexión de la tablestaca", "FS": d.S * 1e-6 * t.sigma_adm / rowe["M"], "Mínimo": 1.0,
                  "Detalle": detalle + "; el esfuerzo admisible ya tiene su margen"})
    if t.h_agua > 0 and not d.arcilla:
        s = sifonamiento(d.h_agua, r.D, d.gamma_sat)
        filas.append({"Verificación": "Sifonamiento del fondo", "FS": s["FS"], "Mínimo": d.FS_sif,
                      "Detalle": f"gradiente de salida {s['i']:.2f}, crítico {s['i_critico']:.2f}"})
    for x in filas:
        x["Estado"] = "Cumple" if x["FS"] >= x["Mínimo"] else "No cumple"
    return filas


def tirante() -> dict | None:
    return disenar_tirante(r, d.sep, d.inc, d.diam, d.FS_t, d.inyectado) if d.anclada else None


with f.dibujo:
    if error is None:
        fondo = d.H + r.D
        fig, (a0, a1) = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True, gridspec_kw={"width_ratios": [1, 2]})
        a0.fill_between([0, 1], -fondo, 0, color="#d8c08c", alpha=0.6)
        a0.fill_between([-1, 0], -fondo, -d.H, color="#d8c08c", alpha=0.6)
        if d.arcilla:
            a0.fill_between([-1, 1], -fondo, -d.H, color="#8c9aa8")
        a0.plot([0, 0], [0, -fondo], color="0.2", lw=3)
        if d.hay_nf:
            a0.plot([0, 1], [-L1, -L1], color="tab:blue", ls=":", lw=1)
            a0.plot([-1, 0], [-L1 - d.h_agua] * 2, color="tab:blue", ls=":", lw=1)
        if d.anclada:
            a0.annotate("", xy=(0, -d.l1), xytext=(0.9, -d.l1),
                        arrowprops={"arrowstyle": "<-", "color": "tab:red"})
        a0.axhline(-(d.H + r.D_teorica), color="0.4", ls="--", lw=0.8)
        a0.set_xlim(-1, 1)
        a0.set_xticks([])
        a0.set_ylabel("Elevación desde la corona [m]", fontsize=8)
        zs, ps = zip(*r.diagrama)
        a1.fill_betweenx([-z for z in zs], ps, 0, color="tab:orange", alpha=0.4)
        a1.plot(ps, [-z for z in zs], color="tab:orange")
        a1.axvline(0, color="0.3", lw=0.8)
        a1.axhline(-d.H, color="0.5", lw=0.8)
        a1.set_xlabel("Presión neta [kPa] (+: hacia la excavación)", fontsize=8)
        for ax in (a0, a1):
            ax.tick_params(labelsize=7)
        a1.grid(alpha=0.3)
        fig.tight_layout(pad=0.3)
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.warning(f"No se puede dibujar la pantalla: {error}")

if f.activo in ("analisis", "verificaciones", "memoria"):
    with f.cuadro:
        if error is not None:
            st.error(error)
            st.stop()
        if f.activo == "analisis":
            encabezado("Análisis", "pantallas")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("D teórica [m]", f"{r.D_teorica:.2f}")
            c2.metric("D de diseño [m]", f"{r.D:.2f}", f"longitud total {r.longitud:.2f} m", delta_color="off")
            metrica(c3, "Momento máximo [kN·m/m]", f"{r.M_max:.1f}", f"z = {r.z_M_max:.2f} m", delta_color="off")
            if r.F_ancla is not None:
                metrica(c4, "Fuerza en el ancla [kN/m]", f"{r.F_ancla:.1f}")
            st.write(f"Ka = {r.Ka:.4f}, Kp de diseño = {r.Kp:.4f}; L3 = {r.L3:.3f} m, L4 = {r.L4:.3f} m; "
                     f"P = {r.P:.2f} kN/m. Módulo de sección requerido: **{r.S_requerido * 1e6:.0f} cm³/m**.")
            st.caption("La NSR-10 no fija un procedimiento para tablestacas; este es el de Das. La "
                       "estabilidad general, la sección, el sifonamiento y el tirante están en el cuadro Verificaciones.")
        elif f.activo == "verificaciones":
            encabezado("Verificaciones", "pantallas")
            c1, c2 = st.columns(2)
            f.widget(c1.number_input, "FS_general", "FS mínimo, estabilidad general", min_value=1.0, max_value=3.0,
                     step=0.05, help="NSR-10 Tabla H.6.9-1: 1.50 permanente y 1.30 temporal (menos de 6 meses).")
            f.widget(c2.number_input, "FS_sif", "FS mínimo, sifonamiento", min_value=1.0, max_value=4.0, step=0.1,
                     help="Das recomienda 1.5. Se revisa en arena si hay diferencia de nivel del agua.")
            c1, c2, c3, c4 = st.columns(4)
            f.widget(c1.number_input, "S", "Módulo de sección S [cm³/m]", min_value=50.0, max_value=20000.0, step=50.0,
                     help="De la tablestaca escogida. Por defecto, una PZ-27.")
            if d.anclada:
                f.widget(c2.number_input, "I", "Inercia I [cm⁴/m]", min_value=100.0, max_value=1000000.0, step=500.0,
                         help="Con la longitud y E da la flexibilidad, y con ella la reducción de momentos de Rowe.")
                f.widget(c3.number_input, "E", "Módulo E [GPa]", min_value=5.0, max_value=250.0, step=1.0)
                if not d.arcilla:
                    f.widget(c4.selectbox, "densidad", "Arena bajo el fondo", ["suelta", "densa"],
                             help="Curva de Rowe: suelta, o densa y grava.")
            d = f.datos()
            mostrar_tabla(verificaciones())
            if d.anclada:
                try:
                    tr = tirante()
                    st.markdown("**Tirante**")
                    c1, c2, c3, c4 = st.columns(4)
                    metrica(c1, "Carga T [kN]", f"{tr['T']:.0f}")
                    c2.metric("Longitud libre [m]", f"{tr['libre']:.1f}")
                    c3.metric("Bulbo [m]", f"{tr['bulbo']:.1f}")
                    c4.metric("Acero [mm²]", f"{tr['As']:.0f}", "0.60 fpu, 1860 MPa", delta_color="off",
                              delta_arrow="off")
                except ValueError as e:
                    st.error(str(e))
        else:
            encabezado("Memoria de cálculo", "pantallas")
            partes = [r.resumen(), "VERIFICACIONES"]
            partes += [f"{x['Verificación']}: FS = {x['FS']:.2f} >= {x['Mínimo']:.2f}  {x['Estado']} ({x['Detalle']})"
                       for x in verificaciones()]
            if d.anclada:
                try:
                    tr = tirante()
                    partes.append(f"Tirante cada {d.sep:g} m a {d.inc:g}°: T = {tr['T']:.1f} kN, longitud libre "
                                  f"{tr['libre']:.2f} m, bulbo {tr['bulbo']:.2f} m (d = {d.diam:g} m, K = {tr['K']:.3f}, "
                                  f"FS = {d.FS_t:g}), acero {tr['As']:.0f} mm2")
                except ValueError as e:
                    partes.append(f"Tirante: {e}")
            f.memoria("\n".join(partes), "Memoria de cálculo de la pantalla")

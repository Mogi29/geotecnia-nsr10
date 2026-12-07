"""Módulo de muro pantalla anclado en un perfil de estratos con c y phi, con
terreno inclinado y Caquot-Kérisel, con el marco de cuadros de flujo_app.py (sin etapas)."""

import math

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from ayuda_app import encabezado
from flujo_app import Cuadro, Flujo, Opcion
from geotecnia_nsr10.pantallas import (PantallaEstratificada, analizar_pantalla, disenar_concreto,
                                       estabilidad_pantalla, revisar_ancla, sifonamiento)
from geotecnia_nsr10.suelo import PerfilSuelo
from unidades_app import metrica
from utilidades_app import config_estratos, dibujar_estratos, estratos_desde_tabla, mostrar_tabla

encabezado("Muro pantalla anclado", "muro_pantalla", nivel="title")

CUADROS = [
    Cuadro("proyecto", "Proyecto", ":material/description:", 0),
    Cuadro("configuracion", "Configuración", ":material/settings:", 0),
    Cuadro("geometria", "Geometría", ":material/straighten:", 1),
    Cuadro("perfil", "Perfil y suelos", ":material/layers:", 2),
    Cuadro("agua", "Agua", ":material/water_drop:", 2),
    Cuadro("ancla", "Ancla", ":material/anchor:", 3),
    Cuadro("analisis", "Análisis", ":material/bar_chart:", 4),
    Cuadro("verificaciones", "Verificaciones", ":material/fact_check:", 4),
    Cuadro("memoria", "Memoria de cálculo", ":material/article:", 5),
]
ADHESION = "a [kPa]"
ESTRATOS_INICIALES = pd.DataFrame([
    ["Arcilla blanda", 7.0, 18.8, 18.8, 10.0, 30.0, 0.0],
    ["Arcilla rígida", 25.0, 19.2, 19.2, 30.0, 28.0, 0.0],
], columns=["Nombre", "Espesor [m]", "gamma [kN/m3]", "gamma_sat [kN/m3]", "c [kPa]", "phi [°]", ADHESION])
CONFIGURACION = [
    Opcion("k_min", "Presión activa mínima, como fracción de la vertical", st.number_input, {
        "min_value": 0.0, "max_value": 0.9, "step": 0.05,
        "help": "Evita que la cohesión anule el empuje. Con 0 solo se quita la tracción."}),
    Opcion("rel_delta", "Fricción suelo-pantalla, delta / phi", st.number_input, {
        "min_value": 0.0, "max_value": 1.0, "step": 0.05, "help": "0: pantalla lisa."}),
    Opcion("FS_pasivo", "Factor de seguridad del pasivo", st.number_input, {
        "min_value": 1.0, "max_value": 2.5, "step": 0.1,
        "help": "Divide la resistencia pasiva (en estratos con phi = 0, la cohesión). Das sugiere 1.5 a 2; si se usa, no "
                "hace falta aumentar la profundidad teórica."}),
    Opcion("aumento", "Aumento de la profundidad teórica [%]", st.number_input, {
        "min_value": 0.0, "max_value": 60.0, "step": 5.0, "help": "Das: 30 a 40 % en pantallas ancladas, con FS = 1."}),
]

f = Flujo("muro_pantalla", CUADROS, comun={
    "k_min": 0.2, "rel_delta": 0.0, "FS_pasivo": 1.0, "aumento": 30.0, "H": 7.0, "beta": 10.0, "espesor": 0.5,
    "fc": 21.0, "fy": 420.0, "estratos": ESTRATOS_INICIALES, "hay_nf": True, "nf": 1.5, "z_ancla": 1.0, "sep": 2.5,
    "inc": 30.0, "libre": 13.0, "bulbo": 14.0, "diam": 0.2, "tau": 67.0, "FS_t": 2.0, "FS_general": 1.5, "FS_sif": 1.5,
})

with f.cuadro:
    if f.activo == "proyecto":
        encabezado("Proyecto", "uso")
        f.cuadro_proyecto()

    elif f.activo == "configuracion":
        encabezado("Configuración", "muro_pantalla")
        f.cuadro_configuracion(CONFIGURACION, "Activo de Coulomb y pasivo de Caquot-Kérisel; soporte libre en la punta.")

    elif f.activo == "geometria":
        encabezado("Geometría", "muro_pantalla")
        c1, c2 = st.columns(2)
        f.widget(c1.number_input, "H", "Altura libre [m]", min_value=1.0, max_value=30.0, step=0.5,
                 help="Desde la corona de la pantalla hasta el fondo de la excavación.")
        f.widget(c2.number_input, "beta", "Inclinación del terreno detrás [°]", min_value=0.0, max_value=40.0, step=1.0,
                 help="Pendiente continua desde la corona. Debe ser menor que phi en los estratos con fricción.")
        c1, c2, c3 = st.columns(3)
        f.widget(c1.number_input, "espesor", "Espesor de la pantalla [m]", min_value=0.2, max_value=2.0, step=0.05)
        f.widget(c2.number_input, "fc", "f'c [MPa]", min_value=17.0, max_value=70.0, step=1.0,
                 help="Resistencia a la compresión del concreto.")
        f.widget(c3.number_input, "fy", "fy [MPa]", min_value=240.0, max_value=550.0, step=10.0,
                 help="Fluencia del acero de refuerzo.")

    elif f.activo == "perfil":
        encabezado("Perfil y suelos", "muro_pantalla")
        st.caption("Desde la corona. Con phi mayor que cero, c y phi son efectivos (c', phi') y la adhesión no se usa. Con "
                   "phi = 0 el estrato va en esfuerzos totales: c es la resistencia no drenada Su y a la adhesión. No use Su "
                   "como c' junto con phi': cuenta la resistencia dos veces.")
        f.tabla("estratos", num_rows="dynamic", hide_index=True, width="stretch", column_config={
            **config_estratos(ESTRATOS_INICIALES),
            ADHESION: st.column_config.NumberColumn(min_value=0.0, step=1.0, help="Adhesión suelo-pantalla, con phi = 0")})

    elif f.activo == "agua":
        encabezado("Agua", "muro_pantalla")
        if f.widget(st.checkbox, "hay_nf", "Hay nivel freático"):
            f.widget(st.number_input, "nf", "Profundidad del nivel freático detrás [m]", min_value=0.0, max_value=40.0,
                     step=0.5, help="Desde la corona.")
            st.caption("La excavación está seca: delante, el agua queda al nivel del fondo. La presión es hidrostática a los "
                       "dos lados, sin flujo bajo la punta, como corresponde a suelos arcillosos.")

    elif f.activo == "ancla":
        encabezado("Ancla", "muro_pantalla")
        c1, c2, c3 = st.columns(3)
        f.widget(c1.number_input, "z_ancla", "Profundidad del ancla [m]", min_value=0.0, max_value=30.0, step=0.25,
                 help="Desde la corona.")
        f.widget(c2.number_input, "sep", "Separación horizontal [m]", min_value=0.5, max_value=6.0, step=0.25)
        f.widget(c3.number_input, "inc", "Inclinación [°]", min_value=0.0, max_value=45.0, step=1.0,
                 help="Hacia abajo, respecto a la horizontal.")
        f.widget(c1.number_input, "libre", "Longitud libre [m]", min_value=0.5, max_value=60.0, step=0.5)
        f.widget(c2.number_input, "bulbo", "Longitud del bulbo [m]", min_value=0.5, max_value=40.0, step=0.5)
        f.widget(c3.number_input, "diam", "Diámetro del bulbo [m]", min_value=0.08, max_value=0.60, step=0.01)
        f.widget(c1.number_input, "tau", "Adherencia última del bulbo [kPa]", min_value=1.0, max_value=2000.0, step=1.0,
                 help="Entre el bulbo y el suelo. En arcilla Das usa 2/3 de la cohesión no drenada; se confirma con pruebas "
                      "de carga.")
        f.widget(c2.number_input, "FS_t", "FS mínimo al arrancamiento", min_value=1.0, max_value=4.0, step=0.1,
                 help="Das: 1.5 a 2.")

# ---------------------------------------------------------------------------
d = f.datos()
error = r = None
try:
    estratos = estratos_desde_tabla(d.estratos)
    adhesiones = d.estratos.loc[d.estratos["Espesor [m]"].notna(), ADHESION].fillna(0.0)
    t = PantallaEstratificada(PerfilSuelo(estratos, d.nf if d.hay_nf else None), d.H, d.z_ancla, d.beta, d.rel_delta,
                              d.k_min, d.FS_pasivo, d.aumento / 100, tuple(float(a) for a in adhesiones))
    r = analizar_pantalla(t)
except ValueError as e:
    error = str(e)


@st.cache_data(show_spinner="Buscando el círculo crítico...")
def _general(clave: str, _r) -> dict:
    g = estabilidad_pantalla(_r)
    return {"FS": g["FS"], "circulo": g["circulo"]}


def verificaciones() -> tuple[list[dict], dict, dict]:
    """Filas de la tabla, el ancla y el refuerzo."""
    a = revisar_ancla(r, d.sep, d.libre, d.bulbo, d.tau, d.diam, d.inc)
    k = disenar_concreto(r, d.espesor, d.fc, d.fy)
    try:
        g = _general(repr(t), r)
        c = g["circulo"]
        filas = [("Estabilidad general, FS (Tabla H.6.9-1)", g["FS"], d.FS_general, g["FS"] >= d.FS_general,
                  f"círculo con centro ({c.xc:.1f}, {c.yc:.1f}) m desde el fondo y R = {c.R:.1f} m, sin contar el ancla")]
    except ValueError as e:
        filas = [("Estabilidad general, FS (Tabla H.6.9-1)", None, d.FS_general, False, str(e))]
    filas += [("Arrancamiento del bulbo, FS", a["FS"], d.FS_t, a["FS"] >= d.FS_t, f"T = {a['T']:.0f} kN por ancla"),
              ("Longitud libre del ancla [m]", d.libre, a["libre_min"], d.libre >= a["libre_min"],
               "el bulbo empieza 1.5 m más allá de la cuña activa")]
    if "phiVc" in k:
        filas.append(("Cortante de la pantalla, phi Vc [kN/m] (C.11.2.1.1)", k["phiVc"], k["Vu"], k["cumple_cortante"],
                      "Vu = 1.6 V en el ancla o en el vano"))
    e = t.perfil.estrato_en(d.H)
    if d.hay_nf and d.nf < d.H and e.c == 0:
        s = sifonamiento(d.H - d.nf, r.D, e.gamma_bajo_nf)
        filas.append(("Sifonamiento del fondo, FS", s["FS"], d.FS_sif, s["FS"] >= d.FS_sif,
                      f"gradiente de salida {s['i']:.2f}; el flujo también reduce el pasivo y aquí no se descuenta"))
    return [{"Verificación": n, "Valor": v, "Mínimo": m, "Estado": "Cumple" if ok else "No cumple", "Detalle": x}
            for n, v, m, ok, x in filas], a, k


def texto_refuerzo(k: dict) -> str:
    if "barra" not in k:
        return f"Flexión: no cumple con Mu = {k['Mu']:.0f} kN·m/m. {k['motivo']}."
    return (f"Refuerzo vertical en cada cara: {k['barra']} cada {100 * k['s']:.1f} cm (Mu = 1.6 M = {k['Mu']:.0f} kN·m/m, "
            f"d = {100 * k['d']:.1f} cm, As = {k['As']:.0f} mm²/m)" + ("" if k["cumple_flexion"] else f". {k['motivo']}"))


with f.dibujo:
    if error is None:
        fondo, ancho = d.H + r.D, 1.1 * max(d.H, d.libre + d.bulbo)
        fig, (a0, a1) = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True, gridspec_kw={"width_ratios": [1.2, 1]})
        z_max = max(fondo, d.z_ancla + (d.libre + d.bulbo) * math.sin(math.radians(d.inc))) + 0.15 * d.H
        dibujar_estratos(a0, estratos, 0, ancho, z_max, d.nf if d.hay_nf else None)
        dibujar_estratos(a0, estratos, -0.4 * ancho, 0, z_max, etiquetas=False)
        a0.fill_between([-0.4 * ancho, 0], -d.H, 0, color="white", zorder=2)
        a0.fill([0, ancho, ancho], [0, 0, ancho * math.tan(math.radians(d.beta))], color="#d9c9a3", ec="0.5", lw=0.5)
        a0.plot([0, 0], [0, -fondo], color="0.2", lw=4, zorder=3)
        cx, cy = math.cos(math.radians(d.inc)), math.sin(math.radians(d.inc))
        for l1, l2, grosor in ((0, d.libre, 1.2), (d.libre, d.libre + d.bulbo, 4)):
            a0.plot([l1 * cx, l2 * cx], [-d.z_ancla - l1 * cy, -d.z_ancla - l2 * cy], color="tab:red", lw=grosor, zorder=3)
        a0.set_xlim(-0.4 * ancho, ancho)
        a0.set_ylabel("Elevación desde la corona [m]", fontsize=8)
        zs, act, pas = zip(*r.diagrama)
        y = [-z for z in zs]
        a1.fill_betweenx(y, act, 0, color="tab:orange", alpha=0.4, label="Detrás")
        a1.fill_betweenx(y, [-p for p in pas], 0, color="tab:green", alpha=0.4, label="Delante")
        a1.plot([a - p for a, p in zip(act, pas)], y, color="0.2", lw=1, label="Neta")
        a1.axhline(-d.H, color="0.5", lw=0.8)
        a1.axvline(0, color="0.3", lw=0.8)
        a1.set_xlabel("Presión con el agua [kPa] (+: hacia la excavación)", fontsize=8)
        a1.legend(fontsize=7)
        a1.grid(alpha=0.3)
        for ax in (a0, a1):
            ax.tick_params(labelsize=7)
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
            encabezado("Análisis", "muro_pantalla")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("D teórica [m]", f"{r.D_teorica:.2f}")
            c2.metric("D de diseño [m]", f"{r.D:.2f}", f"longitud total {r.longitud:.2f} m", delta_color="off")
            metrica(c3, "Momento máximo [kN·m/m]", f"{r.M_max:.1f}", f"z = {r.z_M_max:.2f} m", delta_color="off")
            metrica(c4, "Fuerza en el ancla [kN/m]", f"{r.F_ancla:.1f}")
            mostrar_tabla(t.coeficientes, {"Ka": 3, "Kac": 3, "Kp": 3, "Kpc": 3})
            st.caption("Coeficientes horizontales; Kac y Kpc multiplican a 2c. La NSR-10 no fija un procedimiento para "
                       "pantallas ancladas.")
        elif f.activo == "verificaciones":
            encabezado("Verificaciones", "muro_pantalla")
            c1, c2 = st.columns(2)
            f.widget(c1.number_input, "FS_general", "FS mínimo, estabilidad general", min_value=1.0, max_value=3.0,
                     step=0.05, help="NSR-10 Tabla H.6.9-1: 1.50 permanente y 1.30 temporal (menos de 6 meses).")
            f.widget(c2.number_input, "FS_sif", "FS mínimo, sifonamiento", min_value=1.0, max_value=4.0, step=0.1,
                     help="Se revisa si el suelo del fondo no tiene cohesión. Das recomienda 1.5.")
            d = f.datos()
            filas, a, k = verificaciones()
            mostrar_tabla(filas)
            st.write(texto_refuerzo(k))
            c1, c2 = st.columns(2)
            metrica(c1, "Carga por ancla T [kN]", f"{a['T']:.0f}")
            c2.metric("Acero del ancla [mm²]", f"{a['As']:.0f}", "0.60 fpu, 1860 MPa", delta_color="off", delta_arrow="off")
        else:
            encabezado("Memoria de cálculo", "muro_pantalla")
            filas, a, k = verificaciones()
            partes = [r.resumen(), "VERIFICACIONES"]
            partes += [f"{x['Verificación']}: " + ("-" if x["Valor"] is None else f"{x['Valor']:.2f}")
                       + f", mínimo {x['Mínimo']:.2f}  {x['Estado']} ({x['Detalle']})" for x in filas]
            partes.append(f"Concreto de {d.fc:g} MPa, espesor {d.espesor:g} m, recubrimiento 75 mm. {texto_refuerzo(k)}")
            partes.append(f"Ancla cada {d.sep:g} m a {d.inc:g}°: longitud libre {d.libre:g} m, bulbo {d.bulbo:g} m de "
                          f"{d.diam:g} m de diámetro, adherencia {d.tau:g} kPa, T = {a['T']:.1f} kN, acero {a['As']:.0f} mm2")
            f.memoria("\n".join(partes), "Memoria de cálculo del muro pantalla")

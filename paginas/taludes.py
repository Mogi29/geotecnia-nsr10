"""Página de estabilidad de taludes: Bishop simplificado, Spencer o Fellenius con
búsqueda del círculo crítico.

Marco de cuadros y etapas (flujo_app.py): la geometría y los suelos son
comunes; el nivel freático, la sobrecarga y el sismo son de cada etapa, para
comparar, por ejemplo, la condición estática y la seudoestática."""

import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from ayuda_app import encabezado
from flujo_app import Cuadro, Flujo, Opcion
from geotecnia_nsr10.empujes import SobrecargaFranja
from geotecnia_nsr10.suelo import PerfilSuelo
from geotecnia_nsr10.taludes import (Circulo, Talud, buscar_circulo_critico, fs_bishop, fs_fellenius,
                                     probabilidad_falla)
from utilidades_app import COLORES_ESTRATOS, config_estratos, estratos_desde_tabla, mostrar_tabla

encabezado("Estabilidad de taludes", "taludes", nivel="title")

ESTRATOS_INICIALES = pd.DataFrame([
    ["Arcilla limosa", 10.0, 18.0, 19.0, 20.0, 24.0],
    ["Arena densa", 10.0, 19.0, 20.0, 0.0, 34.0],
], columns=["Nombre", "Espesor [m]", "gamma [kN/m3]", "gamma_sat [kN/m3]", "c [kPa]", "phi [°]"])
PIEZOMETRICA = pd.DataFrame([[0.0, 0.0], [16.0, 4.0], [30.0, 5.0]], columns=["x [m]", "y [m]"])
AGUA = {"no": "Sin agua (profunda)", "horizontal": "Nivel freático horizontal", "linea": "Línea piezométrica",
        "embalse": "Embalse sobre el terreno"}
METODOS = {"bishop": "Bishop simplificado", "spencer": "Spencer", "fellenius": "Fellenius"}

CUADROS = [
    Cuadro("proyecto", "Proyecto", ":material/description:", 0),
    Cuadro("configuracion", "Configuración", ":material/settings:", 0),
    Cuadro("geometria", "Geometría", ":material/landslide:", 1),
    Cuadro("perfil", "Perfil y suelos", ":material/layers:", 2),
    Cuadro("agua", "Agua", ":material/water_drop:", 3),
    Cuadro("sobrecarga", "Sobrecarga", ":material/download:", 3),
    Cuadro("sismo", "Sismo", ":material/earthquake:", 3),
    Cuadro("analisis", "Análisis", ":material/bar_chart:", 4),
    Cuadro("probabilidad", "Probabilidad de falla", ":material/casino:", 4),
    Cuadro("memoria", "Memoria de cálculo", ":material/article:", 5),
]
CONFIGURACION = [
    Opcion("metodo", "Método de análisis", st.selectbox, {
        "format_func": METODOS.get,
        "help": "Bishop simplificado cumple el equilibrio vertical de cada dovela; Spencer cumple el equilibrio "
                "completo (fuerzas y momentos) con fuerzas entre dovelas inclinadas theta, y el círculo crítico "
                "se busca con Bishop; Fellenius ignora las fuerzas entre dovelas y suele ser conservador."}, (list(METODOS),)),
    Opcion("fs_min", "FS mínimo estático", st.number_input, {
        "min_value": 1.0, "max_value": 3.0, "step": 0.05,
        "help": "NSR-10 Tabla H.2.4-1 (diseño): 1.50 en condición estática con agua subterránea normal."}),
    Opcion("fs_min_sismo", "FS mínimo seudoestático", st.number_input, {
        "min_value": 1.0, "max_value": 3.0, "step": 0.05,
        "help": "NSR-10 Tabla H.2.4-1 (diseño): 1.05 con el coeficiente sísmico de diseño. Se usa en las etapas "
                "con sismo."}),
]

f = Flujo("taludes", CUADROS,
          comun={"metodo": "bishop", "fs_min": 1.5, "fs_min_sismo": 1.05, "H": 8.0, "beta": 26.57,
                 "estratos": ESTRATOS_INICIALES, "cov_c": 0.30, "cov_phi": 0.10, "n_mc": 2000},
          etapa={"agua": "horizontal", "nf": 10.0, "piezometrica": PIEZOMETRICA, "y_emb": 4.0, "q": 0.0, "qf": 0.0, "af": 2.0, "bf": 1.0,
                 "sismo": False, "amax": 0.25, "relacion": 0.80})

# ---------------------------------------------------------------------------
# Cuadros de entrada
# ---------------------------------------------------------------------------
with f.cuadro:
    if f.activo == "proyecto":
        encabezado("Proyecto", "uso")
        f.cuadro_proyecto()

    elif f.activo == "configuracion":
        encabezado("Configuración", "taludes")
        f.cuadro_configuracion(CONFIGURACION, "Superficie de falla **circular**, con búsqueda del círculo "
                                              "crítico en una malla de centros refinada.")

    elif f.activo == "geometria":
        encabezado("Geometría", "taludes")
        c1, c2 = st.columns(2)
        f.widget(c1.number_input, "H", "Altura H [m]", min_value=1.0, max_value=60.0, step=0.5,
                 help="Diferencia de elevación entre el pie y la corona del talud.")
        beta = f.widget(c2.number_input, "beta", "Inclinación beta [°]", min_value=5.0, max_value=90.0,
                        step=1.0, help="Ángulo de la cara del talud con la horizontal.")
        st.caption(f"Pendiente equivalente: {1 / math.tan(math.radians(beta)):.2f} H : 1 V. Pie del talud "
                   "en (0, 0); la masa desliza hacia la izquierda.")
        f.nota_etapa("H")

    elif f.activo == "perfil":
        encabezado("Perfil y suelos", "perfil")
        st.caption("Estratos horizontales de arriba hacia abajo, con profundidades medidas desde la corona. "
                   "El perfil debe llegar por debajo del pie (más de H) para que haya círculos de base.")
        f.tabla("estratos", num_rows="dynamic", hide_index=True, width="stretch",
                column_config=config_estratos(ESTRATOS_INICIALES))
        f.nota_etapa("estratos")

    elif f.activo == "agua":
        encabezado("Agua", "perfil")
        agua = f.widget(st.selectbox, "agua", "Agua subterránea", options=list(AGUA), format_func=AGUA.get)
        if agua == "horizontal":
            f.widget(st.number_input, "nf", "Profundidad bajo la corona [m] (>= H)", min_value=0.0, step=0.5,
                     help="Nivel freático horizontal, a la altura del pie o más abajo. Si sube dentro del talud, "
                          "use la línea piezométrica.")
        elif agua == "embalse":
            f.widget(st.number_input, "y_emb", "Nivel del embalse sobre el pie [m]", min_value=0.1, step=0.5,
                     help="Elevación del agua libre desde el pie del talud. El agua dentro del talud queda al mismo "
                          "nivel. Para un desembalse rápido use la línea piezométrica en otra etapa.")
        elif agua == "linea":
            st.caption("Puntos de izquierda a derecha; el pie del talud está en (0, 0). Fuera de los extremos la "
                       "línea sigue horizontal, y nunca pasa de la superficie del terreno.")
            f.tabla("piezometrica", num_rows="dynamic", hide_index=True, width="stretch")
        f.nota_etapa("nf")

    elif f.activo == "sobrecarga":
        encabezado("Sobrecarga", "taludes")
        f.widget(st.number_input, "q", "Sobrecarga q [kPa]", min_value=0.0, max_value=500.0, step=1.0,
                 help="Carga uniforme sobre toda la corona (tráfico, acopios). Se suma al peso de las dovelas.")
        st.markdown("**Sobrecarga en franja**")
        c1, c2, c3 = st.columns(3)
        f.widget(c1.number_input, "qf", "q de la franja [kPa]", min_value=0.0, max_value=500.0, step=5.0,
                 help="Carga en una franja paralela al talud (zapata corrida, vía, acopio). Cero si no hay.")
        f.widget(c2.number_input, "af", "Ancho [m]", min_value=0.1, max_value=100.0, step=0.5,
                 help="Ancho de la franja, perpendicular al talud.")
        f.widget(c3.number_input, "bf", "Distancia al borde [m]", min_value=0.0, max_value=100.0, step=0.5,
                 help="Distancia del borde de la corona al borde cercano de la franja.")
        f.nota_etapa("q")

    elif f.activo == "sismo":
        encabezado("Sismo", "taludes")
        if f.widget(st.checkbox, "sismo", "Incluir sismo",
                    help="Análisis seudoestático: fuerza horizontal kh W en cada dovela. La etapa se compara con "
                         "el FS mínimo seudoestático."):
            c1, c2 = st.columns(2)
            amax = f.widget(c1.number_input, "amax", "a_max [g]", min_value=0.01, max_value=0.95, step=0.01,
                            help="Aceleración máxima del terreno: la del espectro de diseño para periodo cero o "
                                 "la de la microzonificación (NSR-10 H.5.2.5).")
            relacion = f.widget(c2.number_input, "relacion", "k_h / a_max", min_value=0.5, max_value=1.0,
                                step=0.05, help="K_ST / a_max, mínimos de la NSR-10 (Tabla H.5.2-1): 0.80 en suelos "
                                                "y 1.00 en roca con RQD > 50 %, sin análisis de amplificación; 0.67 "
                                                "y 0.50 con amplificación en una y dos dimensiones.")
            st.metric("k_h", f"{amax * relacion:.3f}")
        st.caption("La condición estática y la seudoestática se revisan en etapas separadas.")
        f.nota_etapa("sismo")


# ---------------------------------------------------------------------------
# Cálculo
# ---------------------------------------------------------------------------
def crear_talud(tabla, H, beta, nf, kh, q, franja, linea, embalse) -> Talud:
    return Talud(H, beta, PerfilSuelo(estratos_desde_tabla(tabla), nivel_freatico=nf), kh, q,
                 SobrecargaFranja(*franja) if franja else None, linea, embalse)


@st.cache_data(show_spinner="Buscando el círculo crítico...")
def analizar(tabla: pd.DataFrame, H: float, beta: float, nf, metodo: str, kh: float, q: float,
             franja: tuple | None, linea: tuple | None, embalse: float | None) -> dict:
    talud = crear_talud(tabla, H, beta, nf, kh, q, franja, linea, embalse)
    r = buscar_circulo_critico(talud, metodo)
    c = r["circulo"]
    return {"FS": r["FS"], "xc": c.xc, "yc": c.yc, "R": c.R, "limites": r["limites"],
            "FS_bishop": fs_bishop(talud, c), "FS_fellenius": fs_fellenius(talud, c), "theta": r.get("theta")}


def datos_talud(i: int | None = None) -> dict:
    """Datos de la etapa i (la activa si es None) para crear_talud."""
    d = f.datos(i)
    linea = None
    if d.agua == "linea":
        linea = tuple((float(x), float(y)) for x, y in d.piezometrica.dropna().to_numpy())
    return {"tabla": d.estratos, "H": d.H, "beta": d.beta, "nf": d.nf if d.agua == "horizontal" else None, "linea": linea,
            "embalse": d.y_emb if d.agua == "embalse" else None,
            "kh": d.amax * d.relacion if d.sismo else 0.0, "q": d.q,
            "franja": (d.qf, d.af, d.bf) if d.qf > 0 else None}


@st.cache_data(show_spinner="Simulando...")
def simular(datos: dict, circulo: tuple, cov_c: float, cov_phi: float, n: int) -> dict:
    r = probabilidad_falla(crear_talud(**datos), cov_c, cov_phi, n, Circulo(*circulo))
    return {k: v for k, v in r.items() if k != "circulo"}


def resultado(i: int | None = None) -> dict:
    return analizar(metodo=f.datos(i).metodo, **datos_talud(i))


def fs_requerido(d) -> float:
    return d.fs_min_sismo if d.sismo else d.fs_min


# el círculo crítico solo se busca en el cuadro de análisis (la búsqueda tarda unos segundos)
r = error = None
try:
    talud = crear_talud(**datos_talud())
    if f.activo in ("analisis", "probabilidad", "memoria"):
        r = resultado()
except ValueError as e:
    talud, error = None, str(e)


# ---------------------------------------------------------------------------
# Dibujo del modelo
# ---------------------------------------------------------------------------
def dibujar(talud: Talud, r: dict | None):
    perfil, H = talud.perfil, talud.H
    if r is not None:
        c = Circulo(r["xc"], r["yc"], r["R"])
        xa, xb = r["limites"]
    else:
        c, xa, xb = None, -0.5 * H, talud.x_corona + 0.5 * H
    x_izq = min(xa, 0.0) - 0.4 * H
    x_der = max(xb, talud.x_corona) + 0.4 * H
    if talud.franja is not None:
        x_der = max(x_der, talud.x_corona + talud.franja.distancia + talud.franja.ancho + 0.1 * H)
    y_fondo = -0.6 * H
    if c is not None:
        y_fondo = max(H - perfil.profundidad_total, min(c.base(x) for x in np.linspace(xa, xb, 50)) - 0.3 * H)
    y_fondo = max(y_fondo, H - perfil.profundidad_total)
    y_tope = max(c.yc if c else H, H, talud.embalse or 0) + 0.35 * H
    xs = np.linspace(x_izq, x_der, 400)
    sup = np.array([talud.superficie(x) for x in xs])

    fig, ax = plt.subplots(figsize=(10, 3.6))
    z = 0.0
    for i, e in enumerate(perfil.estratos):
        techo, piso = H - z, H - z - e.espesor
        z += e.espesor
        if techo <= y_fondo:
            break
        arriba = np.minimum(sup, techo)
        ax.fill_between(xs, np.maximum(piso, y_fondo), arriba, where=arriba > max(piso, y_fondo),
                        color=COLORES_ESTRATOS[i % len(COLORES_ESTRATOS)], ec="0.5", lw=0.5,
                        label=f"{e.nombre or f'Estrato {i + 1}'} (c = {e.c:g}, phi = {e.phi:g}°)")
    ax.plot(xs, sup, color="0.2", lw=1.5)
    cargas = [(talud.q, talud.x_corona, x_der)] if talud.q > 0 else []
    if talud.franja is not None:
        borde = talud.x_corona + talud.franja.distancia
        cargas.append((talud.franja.q, borde, borde + talud.franja.ancho))
    for k, (q, x1, x2) in enumerate(cargas):
        y = H + 0.16 * H * k  # la franja va encima de la uniforme
        for x in np.linspace(x1, x2, max(int((x2 - x1) / (0.15 * H)), 2)):
            ax.annotate("", (x, y + 0.01 * H), (x, y + 0.13 * H),
                        arrowprops={"arrowstyle": "->", "color": "tab:purple", "lw": 1})
        ax.plot([x1, x2], [y + 0.13 * H] * 2, color="tab:purple", lw=1, label=f"Sobrecarga {q:g} kPa")
    if talud.nivel_agua(0.0) is not None:
        ax.plot(xs, [talud.nivel_agua(x) for x in xs], color="tab:blue", ls="--", lw=1, label="Nivel freático")
    if talud.embalse is not None:
        ax.fill_between(xs, sup, talud.embalse, where=sup < talud.embalse, color="tab:blue", alpha=0.25, label="Embalse")
    if c is not None:
        for x in np.linspace(xa, xb, 21):
            ax.plot([x, x], [c.base(x), talud.superficie(x)], color="tab:red", lw=0.4, alpha=0.6)
        xarc = np.linspace(xa, xb, 200)
        ax.plot(xarc, [c.base(x) for x in xarc], color="tab:red", lw=2, label=f"Círculo crítico, FS = {r['FS']:.3f}")
        ax.plot(c.xc, c.yc, "o", color="tab:red", ms=4)
        for x in (xa, xb):
            ax.plot([c.xc, x], [c.yc, c.base(x)], color="tab:red", lw=0.6, ls=":")
    ax.set_xlim(x_izq, x_der)
    ax.set_ylim(y_fondo, y_tope)
    ax.set_aspect("equal")
    ax.set_xlabel("x [m]", fontsize=8)
    ax.set_ylabel("Elevación [m]", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=7, frameon=False)
    fig.tight_layout(pad=0.3)
    return fig


with f.dibujo:
    if talud is not None:
        fig = dibujar(talud, r)
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.warning(f"No se puede dibujar el modelo: {error}")
    st.caption(f"Etapa {f.etapa + 1} de {f.n_etapas}. Método: {METODOS[f.valor('metodo')]}."
               + (f" Sismo con k_h = {talud.kh:.3f}." if talud is not None and talud.kh > 0 else ""))


def memoria() -> str:
    """Texto de la memoria, con el círculo crítico de cada etapa."""
    d = f.datos()
    lineas = [f"ESTABILIDAD DE TALUDES - {METODOS[d.metodo]}", f"H = {d.H:g} m, beta = {d.beta:g}°; pie del talud en (0, 0); "
              "profundidades del perfil desde la corona", "", PerfilSuelo(estratos_desde_tabla(d.estratos)).resumen().split("Nivel freático:")[0]]
    for i in range(f.n_etapas):
        di, ri = f.datos(i), resultado(i)
        t, c, fs_min = crear_talud(**datos_talud(i)), Circulo(ri["xc"], ri["yc"], ri["R"]), fs_requerido(di)
        lineas += ["", f"ETAPA {i + 1}: condición {'seudoestática' if di.sismo else 'estática'}",
                   "Agua: " + AGUA[di.agua] + {"horizontal": f" a {di.nf:g} m bajo la corona", "no": "", "embalse": f", a {di.y_emb:g} m sobre el pie", "linea": ", puntos "
                                               + ", ".join(f"({x:g}, {y:g})" for x, y in t.piezometrica or ())}[di.agua],
                   f"Sobrecarga q = {di.q:g} kPa"
                   + (f"; franja de {di.qf:g} kPa, ancho {di.af:g} m, a {di.bf:g} m del borde" if di.qf > 0 else "")
                   + (f"; kh = {t.kh:.3f} (a_max = {di.amax:g} g)" if di.sismo else ""),
                   f"Círculo crítico: centro ({c.xc:.2f}, {c.yc:.2f}) m, R = {c.R:.2f} m, entre x = {ri['limites'][0]:.2f} y "
                   f"{ri['limites'][1]:.2f} m",
                   f"FS = {ri['FS']:.3f} con {METODOS[di.metodo]}"
                   + (f" (theta = {ri['theta']:.1f}°)" if ri["theta"] is not None else "")
                   + f"; en el mismo círculo, Bishop {ri['FS_bishop']:.3f} y Fellenius {ri['FS_fellenius']:.3f}",
                   f"FS mínimo {fs_min:g} (NSR-10 Tabla H.2.4-1) -> {'CUMPLE' if ri['FS'] >= fs_min else 'NO CUMPLE'}"]
    return "\n".join(lineas)


if f.activo == "memoria":
    with f.cuadro:
        encabezado("Memoria de cálculo", "taludes")
        try:
            f.memoria(memoria(), "Memoria de cálculo de estabilidad de taludes")
        except ValueError as e:
            st.error(str(e))

# ---------------------------------------------------------------------------
# Análisis
# ---------------------------------------------------------------------------
if f.activo == "analisis":
    with f.cuadro:
        encabezado(f"Análisis de la etapa {f.etapa + 1}", "taludes")
        if error is not None:
            st.error(error)
            st.stop()
        d = f.datos()
        c = Circulo(r["xc"], r["yc"], r["R"])
        fs_min = fs_requerido(d)
        condicion = "seudoestática" if d.sismo else "estática"
        cumple = r["FS"] >= fs_min
        k1, k2, k3, k4 = st.columns(4)
        k1.metric(f"FS ({METODOS[d.metodo]})", f"{r['FS']:.3f}",
                  None if r.get("theta") is None else f"theta = {r['theta']:.1f}°", delta_color="off")
        k2.metric("Estado", "Cumple" if cumple else "No cumple", f"FS mínimo {fs_min:g}", delta_color="off")
        k3.metric("Bishop / Fellenius (mismo círculo)", f"{r['FS_bishop']:.3f} / {r['FS_fellenius']:.3f}")
        k4.metric("Radio del círculo R [m]", f"{c.R:.2f}", f"centro ({c.xc:.2f}, {c.yc:.2f})",
                  delta_color="off", delta_arrow="off")
        if cumple:
            st.success(f"FS = {r['FS']:.3f} >= {fs_min:g}: el talud cumple en la etapa {f.etapa + 1} (condición {condicion}).")
        else:
            st.error(f"FS = {r['FS']:.3f} < {fs_min:g}: el talud no cumple en la etapa {f.etapa + 1} (condición {condicion}).")
        st.caption("Búsqueda en malla de centros refinada, con círculos de pie, de "
                   "cara y de base.")

        if f.n_etapas > 1:
            encabezado("Comparación de etapas", "taludes", nivel="markdown")
            filas = []
            for i in range(f.n_etapas):
                di = f.datos(i)
                fila = {"Etapa": i + 1, "Agua": AGUA[di.agua], "q [kPa]": di.q,
                        "q franja [kPa]": di.qf, "k_h": di.amax * di.relacion if di.sismo else 0.0,
                        "FS mínimo": fs_requerido(di)}
                try:
                    ri = resultado(i)
                    fila.update({"FS": ri["FS"], "Estado": "Cumple" if ri["FS"] >= fs_requerido(di) else "No cumple"})
                except ValueError as e:
                    fila["Estado"] = str(e)
                filas.append(fila)
            mostrar_tabla(filas, {"FS": 3, "k_h": 3})

elif f.activo == "probabilidad":
    with f.cuadro:
        encabezado(f"Probabilidad de falla de la etapa {f.etapa + 1}", "taludes")
        if error is not None:
            st.error(error)
            st.stop()
        c1, c2, c3 = st.columns(3)
        cov_c = f.widget(c1.number_input, "cov_c", "Coeficiente de variación de c", min_value=0.0, max_value=1.0,
                         step=0.05, help="Desviación estándar / media, igual en todos los estratos.")
        cov_phi = f.widget(c2.number_input, "cov_phi", "Coeficiente de variación de phi", min_value=0.0,
                           max_value=1.0, step=0.01)
        n_mc = f.widget(c3.number_input, "n_mc", "Simulaciones", min_value=500, max_value=20000, step=500)
        try:
            p = simular(datos_talud(), (r["xc"], r["yc"], r["R"]), cov_c, cov_phi, n_mc)
        except ValueError as e:
            st.error(str(e))
            st.stop()
        k1, k2, k3 = st.columns(3)
        k1.metric("Probabilidad de falla", f"{p['pf']:.2%}" if p["pf"] > 0 else f"< {1 / n_mc:.2%}",
                  f"± {p['error_pf']:.2%}", delta_color="off", delta_arrow="off")
        k2.metric("Índice de confiabilidad", f"{p['beta']:.2f}")
        k3.metric("FS medio", f"{p['media']:.3f}", f"desviación {p['desviacion']:.3f}", delta_color="off",
                  delta_arrow="off")
        fig, ax = plt.subplots(figsize=(10, 2.8))
        ax.hist(p["FS"], bins=50, color="#b08d57")
        ax.axvline(1.0, color="tab:red", lw=1.5)
        ax.set_xlabel("FS", fontsize=8)
        ax.set_ylabel("Simulaciones", fontsize=8)
        ax.tick_params(labelsize=7)
        fig.tight_layout(pad=0.3)
        st.pyplot(fig)
        plt.close(fig)
        st.caption("c y phi lognormales e independientes; FS de Bishop en el círculo crítico de los valores medios. "
                   "La NSR-10 no fija una probabilidad de falla máxima: es información adicional al FS.")

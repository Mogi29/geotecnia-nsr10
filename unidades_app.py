"""Unidades tonf y kgf/cm² en la app, y descarga de tablas en Excel.

Los datos se guardan y se calculan siempre en kN, kPa y MPa. Con el selector del
menú lateral en tonf se convierten los datos de entrada (Flujo.widget y
Flujo.tabla), las tablas de resultados (mostrar_tabla) y las métricas (metrica):
la unidad se reconoce entre corchetes en la etiqueta o en el nombre de la
columna. Los dibujos, las notas y las memorias siguen en kN y kPa, con la unidad
escrita.
"""

from __future__ import annotations

import copy
import io
import math
import re

import pandas as pd
import streamlit as st

SISTEMAS = ["kN y kPa", "tonf y kgf/cm²"]
G = 9.80665
# unidad: (unidad nueva, factor, decimales de más)
TONF = {"kN/m3": ("tonf/m³", 1 / G, 1), "kN/m³": ("tonf/m³", 1 / G, 1), "kN·m/m": ("tonf·m/m", 1 / G, 1),
        "kN·m": ("tonf·m", 1 / G, 1), "kN/m": ("tonf/m", 1 / G, 1), "kN": ("tonf", 1 / G, 1),
        "kPa": ("kgf/cm²", 1 / (10 * G), 2), "MPa": ("kgf/cm²", 100 / G, 0)}


def selector_unidades():
    st.sidebar.radio("Unidades", SISTEMAS, key="unidades",
                     help="De los datos y las tablas de resultados. Los dibujos y las memorias van en kN y kPa.")


def convertir(etiqueta: str) -> tuple[str, float, int]:
    """(etiqueta, factor, decimales de más) en el sistema elegido."""
    m = re.search(r"\[([^\]]+)\]", etiqueta)
    if st.session_state.get("unidades") != SISTEMAS[1] or not m or m[1] not in TONF:
        return etiqueta, 1.0, 0
    unidad, factor, extra = TONF[m[1]]
    return etiqueta.replace(m[0], f"[{unidad}]"), factor, extra


def redondear(x):
    """Quita el ruido de convertir de ida y vuelta, que podría sacar un valor de sus límites."""
    return x if x is None or pd.isna(x) else float(f"{x:.10g}")


def _limites(opciones: dict, factor: float) -> dict:
    """min_value, max_value y step de un número, en la unidad nueva."""
    r = {k: v for k, v in opciones.items() if k != "format"}
    for k in ("min_value", "max_value"):
        if r.get(k) is not None:
            r[k] = redondear(r[k] * factor)
    if r.get("step"):
        paso = r["step"] * factor
        cifra = 10 ** math.floor(math.log10(paso))
        r["step"] = redondear(max(round(paso / cifra) * cifra, 0.001))
    return r


def numero(funcion, etiqueta: str, clave: str, valor, kwargs: dict):
    """st.number_input en el sistema elegido; `valor` y el resultado van en kN y kPa."""
    nueva, factor, _ = convertir(etiqueta)
    if factor == 1.0:
        if clave not in st.session_state:
            st.session_state[clave] = valor
        return funcion(etiqueta, key=clave, **kwargs)
    clave += "_tonf"
    if clave not in st.session_state:
        st.session_state[clave] = None if valor is None else redondear(valor * factor)
    kwargs = _limites(kwargs, factor)
    if m := re.match(r"[\d.]+", kwargs.get("placeholder") or ""):
        kwargs["placeholder"] = f"{float(m[0]) * factor:.4g}{kwargs['placeholder'][m.end():]}"
    nuevo = funcion(nueva, key=clave, format="%.3f", **kwargs)
    return None if nuevo is None else redondear(nuevo / factor)


def convertir_tabla(df: pd.DataFrame, config: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """La tabla y su column_config en el sistema elegido."""
    df, config = df.copy(), dict(config or {})
    for col in list(df.columns):
        nueva, factor, _ = convertir(col)
        if factor == 1.0:
            continue
        df[col] = pd.to_numeric(df[col]).astype(float) * factor
        df[col] = df[col].map(redondear)
        c = copy.deepcopy(config.pop(col, None) or st.column_config.NumberColumn())
        # el editor redondea lo que muestra al paso: con el paso convertido, 61.183 se vería 61.000
        c["type_config"] = {**_limites(c["type_config"], factor), "step": 0.001, "format": "%.3f"}
        config[nueva] = c
    return df.rename(columns={c: convertir(c)[0] for c in df.columns}), config


def tabla_en_si(df: pd.DataFrame, columnas: list[str]) -> pd.DataFrame:
    """Inversa de convertir_tabla: `columnas` son los nombres en kN y kPa."""
    df = df.set_axis(columnas, axis=1)
    for col in columnas:
        factor = convertir(col)[1]
        if factor != 1.0:
            df[col] = (df[col].astype(float) / factor).map(redondear)
    return df


def metrica(lugar, etiqueta: str, valor: str, *args, **kwargs):
    """st.metric en el sistema elegido. La unidad va en la etiqueta, "[kPa]", o
    después del número, "120 kN"."""
    nueva, factor, extra = convertir(etiqueta)
    m = re.fullmatch(r"(-?[\d,]*\.?\d+)(?: (\S+))?", valor)
    if factor == 1.0 and m and m[2]:
        unidad, factor, extra = convertir(f"[{m[2]}]")
    if factor != 1.0 and m:
        decimales = len(m[1].partition(".")[2]) + extra
        sufijo = f" {unidad[1:-1]}" if m[2] else ""
        valor = f"{float(m[1].replace(',', '')) * factor:,.{decimales}f}{sufijo}"
    lugar.metric(nueva, valor, *args, **kwargs)


def excel(hojas: dict[str, pd.DataFrame], autor: str = "") -> bytes:
    """Libro de Excel con una tabla por hoja. El autor es el del proyecto."""
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as libro:
        for nombre, df in hojas.items():
            df.to_excel(libro, sheet_name=nombre, index=False)
            hoja = libro.sheets[nombre]
            hoja.freeze_panes = "B2"
            for columna in hoja.columns:
                ancho = max(len(str(round(c.value, 3) if isinstance(c.value, float) else c.value or "")) for c in columna)
                hoja.column_dimensions[columna[0].column_letter].width = ancho + 2
                for celda in columna[1:]:
                    if isinstance(celda.value, float):
                        celda.number_format = "0.00"
        libro.book.properties.creator = libro.book.properties.lastModifiedBy = autor
    return salida.getvalue()


def boton_excel(hojas: dict[str, pd.DataFrame], archivo: str, autor: str, clave: str):
    try:
        datos = excel(hojas, autor)
    except ImportError:
        st.caption("Para descargar en Excel instale openpyxl (pip install openpyxl).")
        return
    st.download_button("Descargar Excel", datos, archivo,
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       icon=":material/table_view:", key=clave)

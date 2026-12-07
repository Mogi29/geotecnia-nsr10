"""Interfaz web de geotecnia_nsr10: una suite de módulos de geotecnia, uno
por página, al estilo de los programas de GEO5.

Ejecutar:  streamlit run app.py

Cada módulo está en la carpeta paginas/; aquí solo se define el menú. Los
textos de ayuda están en ayuda/ y las utilidades comunes en utilidades_app.py
y ayuda_app.py.
"""

import streamlit as st

from unidades_app import selector_unidades

st.set_page_config(page_title="Geotecnia NSR-10", layout="wide")

MODULOS = {
    "": [st.Page("paginas/inicio.py", title="Inicio", icon=":material/home:", default=True)],
    "Cimentaciones": [
        st.Page("paginas/zapatas.py", title="Zapatas aisladas", icon=":material/foundation:"),
        st.Page("paginas/medianeras.py", title="Zapatas medianeras y combinadas", icon=":material/border_left:"),
        st.Page("paginas/pilotes.py", title="Pilotes", icon=":material/vertical_align_bottom:"),
        st.Page("paginas/grupo_pilotes.py", title="Grupos de pilotes", icon=":material/view_module:"),
        st.Page("paginas/asentamientos.py", title="Asentamientos", icon=":material/south:"),
    ],
    "Estructuras de contención": [
        st.Page("paginas/muros.py", title="Muros de contención", icon=":material/fence:"),
        st.Page("paginas/empujes.py", title="Empujes de tierras", icon=":material/east:"),
        st.Page("paginas/pantallas.py", title="Pantallas", icon=":material/view_week:"),
        st.Page("paginas/muro_pantalla.py", title="Muro pantalla anclado", icon=":material/anchor:"),
    ],
    "Estabilidad": [
        st.Page("paginas/taludes.py", title="Taludes", icon=":material/landslide:"),
        st.Page("paginas/licuacion.py", title="Licuación", icon=":material/waves:"),
    ],
    "Ensayos de campo": [
        st.Page("paginas/spt.py", title="Ensayo SPT", icon=":material/straighten:"),
        st.Page("paginas/cpt.py", title="Ensayo CPT", icon=":material/arrow_downward:"),
    ],
    "Ayuda": [
        st.Page("paginas/ayuda.py", title="Ayuda y teoría", icon=":material/help:"),
    ],
}

pagina = st.navigation(MODULOS, expanded=True)  # sin expanded, el selector de unidades esconde los últimos módulos
selector_unidades()
pagina.run()

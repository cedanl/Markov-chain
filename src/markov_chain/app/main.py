"""Ingang van de app: paginaconfiguratie en navigatie."""

from pathlib import Path

import streamlit as st

from markov_chain.app.ui import DATA

APP = Path(__file__).resolve().parent
PAGINAS = APP / "paginas"

ASSETS = APP / "assets"

st.set_page_config(
    page_title="Studentenprognose MBO",
    page_icon=str(ASSETS / "npuls-beeldmerk-zwart.png"),
    layout="wide",
)
st.logo(
    str(ASSETS / "npuls-logo.svg"),
    size="large",
    icon_image=str(ASSETS / "npuls-beeldmerk-zwart.png"),
)
# Paginatitels krijgen een oranje streep, zoals de label-pil in de Npuls-huisstijl.
st.html(
    """<style>
    [data-testid="stHeading"] h1::after {
        content: ""; display: block; width: 3rem; height: 0.4rem;
        margin-top: 0.75rem; border-radius: 9999px; background: #DD784B;
    }
    </style>"""
)
start = st.Page(PAGINAS / "start.py", title="Data kiezen", url_path="data")
if DATA not in st.session_state:
    # Zonder gekozen data is alleen het startscherm bereikbaar.
    st.navigation([start], position="hidden").run()
else:
    overzicht = st.Page(PAGINAS / "overzicht.py", title="Overzicht", default=True)
    pagina = st.navigation(
        [
            overzicht,
            st.Page(PAGINAS / "historische_data.py", title="Historische data"),
            st.Page(PAGINAS / "markov_model.py", title="Markov-model"),
            st.Page(PAGINAS / "prognose.py", title="Prognose"),
            st.Page(PAGINAS / "modelvalidatie.py", title="Modelvalidatie"),
            st.Page(PAGINAS / "modeluitleg.py", title="Modeluitleg"),
            st.Page(PAGINAS / "rekenvoorbeeld_m1.py", title="Rekenvoorbeeld M1"),
            start,
        ]
    )
    # Na het kiezen van data door naar het overzicht.
    if st.session_state.pop("naar_overzicht", False) and pagina.url_path == "data":
        st.switch_page(overzicht)
    pagina.run()

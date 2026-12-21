"""Ingang van de app: paginaconfiguratie en navigatie."""

from pathlib import Path

import streamlit as st

from markov_chain.app.ui import upload_veld

APP = Path(__file__).resolve().parent
PAGINAS = APP / "paginas"

st.set_page_config(page_title="Studentenprognose MBO", page_icon="🎓", layout="wide")
st.logo(str(APP / "assets" / "npuls-logo.svg"))
upload_veld()
st.navigation(
    [
        st.Page(PAGINAS / "overzicht.py", title="Overzicht", default=True),
        st.Page(PAGINAS / "historische_data.py", title="Historische data"),
        st.Page(PAGINAS / "markov_model.py", title="Markov-model"),
        st.Page(PAGINAS / "prognose.py", title="Prognose"),
        st.Page(PAGINAS / "modelvalidatie.py", title="Modelvalidatie"),
        st.Page(PAGINAS / "modeluitleg.py", title="Modeluitleg"),
        st.Page(PAGINAS / "rekenvoorbeeld_m1.py", title="Rekenvoorbeeld M1"),
    ]
).run()

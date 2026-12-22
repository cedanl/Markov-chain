import base64
from pathlib import Path

import streamlit as st

from markov_chain.app.ui import DATA, kies_data, kies_demodata

ILLUSTRATIE = base64.b64encode(
    (Path(__file__).parents[1] / "assets" / "laptop-dashboard.svg").read_bytes()
).decode()
# Npuls-roze vlak met zwarte tekst en een blauwe label-pil met witte tekst.
st.html(
    f"""
    <section style="background:#F4D9DC; border-radius:20px; padding:2.5rem 3rem;
        display:flex; align-items:center; justify-content:space-between; gap:2rem;
        flex-wrap:wrap; color:#000000;">
      <div style="flex:1 1 24rem; max-width:44rem;">
        <span style="display:inline-block; background:#3D68EC; color:#FFFFFF;
            border-radius:9999px; padding:0.3rem 0.9rem; font-size:0.78rem; font-weight:600;
            letter-spacing:0.08em; text-transform:uppercase;">
          Doorstroom · uitstroom · totaal</span>
        <h1 style="margin:0.9rem 0 0.6rem; font-size:2.75rem; font-weight:600;
            line-height:1.15;">Studentenprognose MBO</h1>
        <p style="font-size:1.1rem; margin:0;">Voorspel hoeveel mbo-studenten doorstromen en
          uitstromen, en hoeveel er in totaal ingeschreven staan. De instroom is die van het
          laatste bekende jaar. Alles draait op deze computer; er gaat geen studentdata naar
          buiten.</p>
      </div>
      <img src="data:image/svg+xml;base64,{ILLUSTRATIE}" alt=""
        style="width:min(280px, 100%); flex:0 0 auto;">
    </section>
    """
)
if DATA in st.session_state:
    st.success(f"Gekozen data: {st.session_state[DATA]['label']}. Kies hieronder om te wisselen.")

eigen, demo = st.columns(2, border=True)
with eigen:
    st.subheader("Eigen data")
    st.write(
        "Een CSV-, Excel- of Numbers-bestand met één regel per inschrijving per studiejaar. "
        "Nodig zijn de kolommen Studiejaar, Deelnemernummer, begindatum, einddatum, niveau "
        "en College, over minstens zes opeenvolgende studiejaren."
    )
    bestand = st.file_uploader("Studentbestand", label_visibility="collapsed")
    if (
        bestand is not None
        and st.session_state.get(DATA, {}).get("sleutel") != bestand.file_id
        and kies_data(bestand.name, bestand.file_id, bestand.getvalue())
    ):
        st.rerun()
with demo:
    st.subheader("Synthetische demodata")
    st.write(
        "Verzonnen studenten van een fictieve instelling, 2015–2024. "
        "Om de app te verkennen zonder eigen data."
    )
    if st.button("Gebruik demodata", key="demo", type="primary") and kies_demodata():
        st.rerun()

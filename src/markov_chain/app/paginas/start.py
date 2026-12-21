import streamlit as st

from markov_chain.app.ui import DATA, kies_data, kies_demodata

st.title("Studentenprognose MBO")
st.write(
    "Voorspel instroom, doorstroom en uitstroom van mbo-studenten met een Markov-model. "
    "Alles draait op deze computer; er gaat geen studentdata naar buiten."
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
    if st.button("Gebruik demodata", key="demo") and kies_demodata():
        st.rerun()

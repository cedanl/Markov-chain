import streamlit as st

from markov_chain.analyse import LABELS, MODELS, forecast_table, history
from markov_chain.app.ui import calculate, groepsgrafiek, marges, notice, setup, sprongcontrole

df, years, train, test, model, horizon, variant = setup()
st.title("Studentenprognose MBO")
st.write(f"Interactief Markov-dashboard | {LABELS[variant]} | {MODELS[model]}")
h = history(df, years)
f, e, _, r = calculate(
    df, variant, years, list(range(years[-1] + 1, years[-1] + horizon + 1)), model
)
notice(r)
sprongcontrole(df, years, f, e, variant)
p = forecast_table(f, e)
for c, k in zip(st.columns(4), ["Totaal", "Instroom", "Doorstroom", "Uitstroom"]):
    c.metric(f"{k} {years[-1]}", f"{h.iloc[-1][k]:,.0f}", border=True)
st.columns(4)[0].metric(f"Prognose {years[-1] + 1}", f"{p.iloc[0].Totaal:,.0f}", border=True)
marge = marges(df, train, test, model) if variant == "M5" else None
groepsgrafiek(df, years, f, e, variant, "overzicht", marge)
with st.expander("Definities en aannames"):
    st.markdown(
        "Instroom: eerste waarneming of terugkeer na onderbreking. Doorstroom: aanwezig in twee opeenvolgende jaren. Uitstroom: niet aanwezig in het volgende jaar. Peildatum: 1 oktober. Validatie gebruikt bekende instroom; prognose gebruikt de laatste instroom. Uitstroom wordt toegerekend aan de herkomst. Jaar bij M1 is verblijfsjaar binnen de instelling, bij M2 en M4 jaar binnen het niveau, bij M3 jaar binnen het college. Een collegewissel begint bij M3 opnieuw op jaar 1. In het eerste datajaar bepaalt de begindatum of een student nieuw is en in welk jaar hij zit. Lege overgangsrijen krijgen een behoudstatus. Geen diplomaverdeling of onzekerheidsintervallen."
    )
    st.caption(
        "Corona: 2020 → 2021 krijgt extra gewicht en 2021 → 2022 minder gewicht (0–5%). Geen correctie op studentenaantallen."
    )

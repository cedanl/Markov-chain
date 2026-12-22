import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from markov_chain.analyse import groups, metrics
from markov_chain.app.ui import PALET, THEMA, download, setup, validation

df, years, train, test, model, horizon, variant = setup()
st.title("Modelvalidatie")
st.write(
    f"Training {train[0]}–{train[-1]} | Test {test[0]}–{test[-1]} | {len(train) - 1} overgangsjaren"
)
split = pd.DataFrame(
    {
        "Studiejaar": years,
        "Periode": [
            "Training" if y in train else ("Test" if y in test else "Uitgesloten") for y in years
        ],
        "Waarde": 1,
    }
)
st.plotly_chart(
    px.bar(
        split,
        x="Studiejaar",
        y="Waarde",
        color="Periode",
        color_discrete_map={
            "Training": PALET[0],
            "Test": PALET[1],
            "Uitgesloten": THEMA["borderColor"],
        },
    )
    .update_layout(yaxis_visible=False, height=220)
    .update_xaxes(dtick=1),
    width="stretch",
)
st.caption(
    "Uitgesloten jaren tellen niet mee voor de overgangsmatrices van de validatie. Vergelijk modellen bij voorkeur op dezelfde testperiode. De definitieve prognose gebruikt alle beschikbare jaren."
)

grouplist = groups(variant)
level = st.selectbox("Rapportageniveau", list(grouplist))
d = validation(
    df,
    variant,
    train,
    test,
    grouplist[level],
    st.checkbox("Vergelijk alle geschikte M1–M4 varianten"),
)
d = d.copy()
d["Absolute fout"] = d.Verschil.abs()
d["Kwadratische fout"] = d.Verschil**2
d["Absolute fout %"] = d["Fout %"].abs()
m = metrics(d, ["Onderdeel", "Model"])
j = metrics(d, ["Onderdeel", "Model", "Studiejaar"])

for onderdeel in ["Doorstroom", "Uitstroom"]:
    st.header(onderdeel)
    st.subheader("Foutmaten over alle testjaren")
    st.dataframe(
        m.loc[m.Onderdeel.eq(onderdeel)].drop(columns="Onderdeel").round(2), hide_index=True
    )
    st.subheader("Foutmaten per testjaar")
    st.dataframe(
        j.loc[j.Onderdeel.eq(onderdeel)].drop(columns="Onderdeel").round(2), hide_index=True
    )

st.header("Werkelijk versus voorspeld")
k = st.radio("Onderdeel", ["Doorstroom", "Uitstroom"], horizontal=True)
g = d[d.Onderdeel.eq(k)]
a = g.groupby(["Model", "Studiejaar"])[["Werkelijk", "Voorspeld"]].sum().reset_index()
a["Verschil"] = a.Voorspeld - a.Werkelijk
a["Absoluut verschil"] = a.Verschil.abs()
a["Fout %"] = 100 * a.Verschil / a.Werkelijk.replace(0, np.nan)
fig = px.line(a, x="Studiejaar", y="Voorspeld", color="Model", markers=True)
w = a.drop_duplicates("Studiejaar").sort_values("Studiejaar")
fig.add_scatter(x=w.Studiejaar, y=w.Werkelijk, name="Werkelijk")
st.plotly_chart(fig, width="stretch")
st.plotly_chart(
    px.bar(a, x="Studiejaar", y="Fout %", color="Model", barmode="group"), width="stretch"
)
st.dataframe(a.round(2), hide_index=True)
st.subheader("Detail per rapportagegroep")
st.dataframe(g.round(2), hide_index=True)
st.caption(
    "Verschil = voorspeld minus werkelijk. MSE is de gemiddelde kwadratische fout; RMSE is de wortel daarvan. MAPE sluit werkelijke nullen uit. Instroom is bekend tijdens validatie. Foutmaten worden berekend over de gekozen rapportagegroep en studiejaar. Instroom is bekend en dus geen onafhankelijke voorspelling."
)
download({"Totaal": m, "Per jaar": j, "Details": d}, "validatie")

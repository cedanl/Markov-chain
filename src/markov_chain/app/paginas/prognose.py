import pandas as pd
import plotly.express as px
import streamlit as st

from markov_chain.analyse import LABELS, forecast_table, groepsnaam, groups
from markov_chain.app.ui import (
    calculate,
    download,
    groepsgrafiek,
    marges,
    notice,
    setup,
    sprongcontrole,
)

df, years, train, test, model, horizon, variant = setup()
st.title("Studentenprognose")
st.caption(LABELS[variant])
targets = list(range(years[-1] + 1, years[-1] + horizon + 1))
f, e, _, r = calculate(df, variant, years, targets, model)
notice(r)
sprongcontrole(df, years, f, e, variant)
p = forecast_table(f, e)
y = st.selectbox("Prognosejaar", targets)
for c, k in zip(st.columns(4), ["Totaal", "Instroom", "Doorstroom", "Uitstroom"]):
    c.metric(k, f"{p.loc[p.Studiejaar.eq(y), k].iloc[0]:,.0f}", border=True)
st.caption(
    "Instroom: die van het laatste bekende jaar. Het model voorspelt doorstroom en uitstroom."
)
marge = marges(df, train, test, model) if variant == "M5" else None
groepsgrafiek(df, years, f, e, variant, "prognose", marge)
st.dataframe(p.round(2), hide_index=True)
if variant == "M5":
    st.caption(
        "Bij M5 tellen instroom en uitstroom ook wissels tussen opleidingen mee. Ze zijn daarom "
        "hoger dan de instroom en uitstroom van de instelling."
    )
exports = {"Instelling": p, "Status": f, "Uitstroom status": e}
if marge is not None:
    st.subheader("Prognose en foutmarge per opleiding")
    nu = (
        df[df.studiejaar.eq(years[-1])].groupby("opleiding").size().rename(f"Studenten {years[-1]}")
    )
    prognose = (
        forecast_table(f, e, ["opleiding"])
        .query("Studiejaar == @y")
        .set_index("opleiding")
        .Totaal.rename(f"Prognose {y}")
    )
    overzicht = (
        pd.concat([nu, prognose], axis=1)
        .join(marge.set_index("opleiding"))
        .rename_axis("Opleiding")
        .reset_index()
        .sort_values("Foutmarge (%)")
    )
    exports["Per opleiding"] = overzicht
    st.dataframe(
        overzicht,
        hide_index=True,
        column_config={
            c: st.column_config.NumberColumn(format="%d" if c == nu.name else "%.1f")
            for c in overzicht.columns[1:]
        },
    )
    st.caption(
        f"Foutmarge: hoe ver de prognose van het totaal er in de testjaren {test[0]}–{test[-1]} "
        "gemiddeld naast zat, in studenten en als percentage van het werkelijke aantal. "
        "Gesorteerd van kleinste naar grootste foutmarge. Een wissel van opleiding telt als "
        "uitstroom bij de oude en instroom bij de nieuwe opleiding."
    )
for label, group in groups(variant).items():
    if not group or group == ["opleiding"]:
        continue
    q = forecast_table(f, e, group)
    exports[label] = q
    st.subheader(label)
    st.dataframe(q.round(2), hide_index=True)
    q["Groep"] = groepsnaam(q, group)
    st.plotly_chart(px.bar(q[q.Studiejaar.eq(y)], x="Groep", y="Totaal"), width="stretch")
st.caption(
    "Uitstroom per groep betreft vertrek uit de onderzochte instelling, toegerekend aan de herkomstgroep. Geen verdeelprognose."
)
download(exports, "prognose")

import plotly.express as px
import streamlit as st

from markov_chain.analyse import LABELS, forecast_table, groups, history
from markov_chain.app.ui import calculate, chart, download, notice, setup

df, years, train, test, model, horizon, variant = setup()
st.title("Studentenprognose")
st.caption(LABELS[variant])
targets = list(range(years[-1] + 1, years[-1] + horizon + 1))
f, e, _, r = calculate(df, variant, years, targets, model)
notice(r)
p = forecast_table(f, e)
y = st.selectbox("Prognosejaar", targets)
for c, k in zip(st.columns(4), ["Totaal", "Instroom", "Doorstroom", "Uitstroom"]):
    c.metric(k, f"{p.loc[p.Studiejaar.eq(y), k].iloc[0]:,.0f}")
chart(
    history(df, years),
    p,
    st.selectbox("Studentenstroom", ["Totaal", "Instroom", "Doorstroom", "Uitstroom"]),
)
st.dataframe(p.round(2), hide_index=True)
exports = {"Instelling": p, "Status": f, "Uitstroom status": e}
for label, group in groups(variant).items():
    if not group:
        continue
    q = forecast_table(f, e, group)
    exports[label] = q
    st.subheader(label)
    st.dataframe(q.round(2), hide_index=True)
    q["Groep"] = q[group].astype(str).agg(" / ".join, axis=1)
    st.plotly_chart(px.bar(q[q.Studiejaar.eq(y)], x="Groep", y="Totaal"), use_container_width=True)
    choice = st.selectbox("Historie en prognose – " + label, sorted(q.Groep.unique()))
    d = df[df[group].astype(str).agg(" / ".join, axis=1).eq(choice)]
    chart(history(d, years), q[q.Groep.eq(choice)], "Totaal")
st.caption(
    "Uitstroom per groep betreft vertrek uit de onderzochte instelling, toegerekend aan de herkomstgroep. Geen verdeelprognose."
)
download(exports, "prognose")

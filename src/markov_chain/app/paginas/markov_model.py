import pandas as pd
import streamlit as st

from markov_chain.analyse import LABELS
from markov_chain.app.ui import calculate, download, notice, setup
from markov_chain.hierarchisch_model import states, stromen_voor

df, years, train, test, model, horizon, variant = setup()
st.title("Overgangsmatrix")
st.caption(LABELS[variant])
kind = st.radio("Matrix", ["Historisch", "Validatie", "Prognose"], horizontal=True)
opleiding = st.selectbox("Opleiding", sorted(df.opleiding.unique())) if variant == "M5" else None
if kind == "Historisch":
    y = st.selectbox("Beginjaar overgang", years[:-1])
    d = stromen_voor(df, variant)
    if opleiding is not None:
        d = d[d.opleiding.eq(opleiding)]
    d["Van"] = states(d, variant).map(" | ".join)
    g = d.groupby("student_id")
    d["Naar"] = g.Van.shift(-1).where(g.studiejaar.shift(-1).eq(d.studiejaar + 1))
    d.loc[d.uitstroom.eq(1), "Naar"] = "uitstroom"
    q = d[d.studiejaar.eq(y)]
    p = pd.crosstab(q.Van, q.Naar, normalize="index")
    labels = sorted(set(p.index) | set(p.columns) | {"uitstroom"})
    p = p.reindex(index=labels, columns=labels)
    p.loc["uitstroom"] = 0
    p.loc["uitstroom", "uitstroom"] = 1
    st.caption("Niet waargenomen rijen blijven leeg.")
else:
    tr = train if kind == "Validatie" else years
    targets = test if kind == "Validatie" else list(range(years[-1] + 1, years[-1] + horizon + 1))
    _, _, mat, r = calculate(df, variant, tr, targets, model, kind == "Validatie")
    notice(r)
    y = st.selectbox("Doeljaar", targets)
    p = mat[y] if opleiding is None else mat[y].get(opleiding)
    if p is None:
        st.info("Geen studenten bij deze opleiding in de trainjaren.")
        st.stop()
st.write(f"{len(p)} statussen")
s = st.selectbox("Status selecteren", list(p.index))
richting = st.radio(
    "Richting", ["Van geselecteerde status", "Naar geselecteerde status"], horizontal=True
)
if richting.startswith("Van"):
    detail = pd.DataFrame({"Van": s, "Naar": p.columns, "Kans (%)": p.loc[s].to_numpy() * 100})
else:
    detail = pd.DataFrame({"Van": p.index, "Naar": s, "Kans (%)": p[s].to_numpy() * 100})
st.dataframe(detail.round(2), hide_index=True)
st.subheader("Volledige overgangsmatrix (%)")
st.dataframe((p * 100).round(2))
download({"Matrix (%)": (p * 100).rename_axis("Van").reset_index(), "Van naar": detail}, "matrix")

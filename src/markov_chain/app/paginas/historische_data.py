import plotly.express as px
import streamlit as st

from markov_chain.analyse import LABELS, history
from markov_chain.app.ui import setup

df, years, *_ = setup()
st.title("Historische studentenaantallen")
st.caption(LABELS[st.session_state.variant])
df = df.assign(college=df.college.fillna("Onbekend"))
n = st.multiselect("Niveau", sorted(df.niveau.unique()), default=sorted(df.niveau.unique()))
c = st.multiselect("College", sorted(df.college.unique()), default=sorted(df.college.unique()))
d = df[df.niveau.isin(n) & df.college.isin(c)]
zichtbare_jaren = years[-6:]
h = history(d, years)
st.plotly_chart(
    px.line(
        h[h.Studiejaar.isin(zichtbare_jaren)],
        x="Studiejaar",
        y=["Totaal", "Instroom", "Doorstroom", "Uitstroom"],
        markers=True,
    ),
    use_container_width=True,
)
st.dataframe(h, hide_index=True)
st.caption(
    "Uitstroom is gekoppeld aan het volgende studiejaar en aan het college/niveau van vertrek. Stromen zijn gedefinieerd voor de gehele onderzochte populatie."
)
for k in ["niveau", "college"]:
    g = d.groupby(["studiejaar", k]).student_id.nunique().reset_index(name="Studenten")
    st.plotly_chart(
        px.line(
            g[g.studiejaar.isin(zichtbare_jaren)],
            x="studiejaar",
            y="Studenten",
            color=k,
            markers=True,
        ),
        use_container_width=True,
    )
st.subheader("Studenten per opleiding")
per_opleiding = (
    d[d.studiejaar.isin(zichtbare_jaren)]
    .pivot_table(
        index="opleiding",
        columns="studiejaar",
        values="student_id",
        aggfunc="nunique",
        fill_value=0,
    )
    .sort_values(zichtbare_jaren[-1], ascending=False)
)
st.dataframe(per_opleiding.rename(columns=str), use_container_width=True)
st.caption(
    "Opleidingsnaam uit de crebo-koppeltabel. Crebo's die daar niet in staan heten 'Onbekende opleiding'."
)

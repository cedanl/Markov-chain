import pandas as pd
import streamlit as st

from markov_chain.analyse import MODELS, forecast_table, metrics
from markov_chain.app.ui import calculate, notice, setup
from markov_chain.hierarchisch_model import compare_actual, corona_weights, states

df, years, train, test, model, horizon, variant = setup()
st.title("Rekenvoorbeeld M1")
st.caption(
    "Uitsluitend werkelijke brongegevens en daarop berekende voorspellingen. Deze pagina gebruikt altijd M1."
)
y = test[0]
f, e, mat, repairs = calculate(df, "M1", train, [y], model, True)
notice(repairs)
p = mat[y]
d = df[df.studiejaar.eq(train[-1])]
counts = states(d, "M1").map(" | ".join).value_counts().reindex(p.index, fill_value=0)
counts.loc["uitstroom"] = 0
flows = p.mul(counts, axis=0)
incoming = flows.sum(axis=0)
new = f.set_index("Status").Instroom.reindex(p.columns, fill_value=0)
result = incoming + new
st.write(f"Training: {train[0]}–{train[-1]} | Testjaar: {y} | Methode: {MODELS[model]}")
st.header("1. Werkelijke beginpopulatie")
st.write(f"Aantal studenten per M1-status op 1 oktober {train[-1]}.")
st.dataframe(counts.rename("Beginpopulatie").to_frame())
st.metric("Totaal beginpopulatie", f"{counts.sum():,.0f}", border=True)
st.header("2. Coronacorrectie")
pct = st.session_state.corona_pct
cy = list(train[:-1])
st.dataframe(
    pd.DataFrame(
        {"Overgang": [f"{t} → {t + 1}" for t in cy], "Gewicht (%)": 100 * corona_weights(cy, pct)}
    ),
    hide_index=True,
)
st.caption(
    "Dit zijn de coronagewichten; de gekozen methode kan daarnaast eigen jaarwegingen gebruiken. Historische aantallen veranderen niet."
)
st.header("3. Berekende overgangsmatrix")
st.dataframe((p * 100).round(2))
st.caption("Overgangskansen in procenten. Elke rij telt vóór afronding op tot 100%.")
st.header("4. Berekening van studentenstromen")
st.latex(r"F_{ij}=N_i\times P_{ij}")
st.write(
    "Per herkomststatus vermenigvuldigen we het werkelijke aantal studenten met de geschatte overgangskans."
)
st.dataframe(flows.round(2))
origin = st.selectbox("Herkomststatus", [s for s in p.index if s != "uitstroom"])
st.dataframe(
    pd.DataFrame(
        {
            "Naar": p.columns,
            "Beginpopulatie": counts[origin],
            "Kans (%)": 100 * p.loc[origin].values,
            "Voorspeld aantal": flows.loc[origin].values,
        }
    ).round(2),
    hide_index=True,
)
st.header("5. Doorstroom en bekende instroom optellen")
st.dataframe(
    pd.DataFrame({"Uit overgang": incoming, "Werkelijke instroom": new, "Resultaat": result}).round(
        2
    )
)
st.caption(
    "Uitstroom is geen actieve populatie in het volgende jaar. De instroom komt uit het werkelijke testjaar."
)
summary = forecast_table(f, e)
st.dataframe(summary.round(2), hide_index=True)
through = float(f.Doorstroom.sum())
out = float(e.Uitstroom.sum())
intake = float(f.Instroom.sum())
for col, label, value in zip(
    st.columns(4),
    ["Doorstroom", "Uitstroom", "Instroom", "Totaal actief"],
    [through, out, intake, through + intake],
):
    col.metric(label, f"{value:,.2f}", border=True)
st.write(f"Studentenbalans: {counts.sum():.2f} − {out:.2f} + {intake:.2f} = {through + intake:.2f}")
st.header("6. Validatie met werkelijke aantallen")
actual = compare_actual(df, f, e, [y], [])
st.dataframe(actual.round(2), hide_index=True)
st.dataframe(metrics(actual, ["Onderdeel"]).round(2), hide_index=True)
st.caption(
    "Alleen doorstroom en uitstroom worden gevalideerd. Bij één testjaar zijn MAE en RMSE per onderdeel gelijk aan de absolute fout."
)

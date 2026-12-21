"""Gedeelde onderdelen van de app-pagina's: data laden, zijbalk, grafieken, downloads."""

from io import BytesIO

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from markov_chain.analyse import LABELS, MODELS, laad_studentdata
from markov_chain.hierarchisch_model import VARIANTEN, compare_actual, fit_predict
from markov_chain.inlezen import DataError
from markov_chain.synthetisch import DEMO_PAD

UPLOAD = "upload"


@st.cache_data(show_spinner="Studentdata inlezen...", max_entries=3)
def load(sleutel: str, _bron) -> pd.DataFrame:
    """Lees en bewerk de studentdata; ``sleutel`` bepaalt wanneer opnieuw wordt ingelezen."""
    return laad_studentdata(_bron)


def upload_veld() -> None:
    """Uploadveld in de zijbalk; zonder bestand gebruikt de app de demodata."""
    st.sidebar.file_uploader(
        "Eigen studentbestand",
        key=UPLOAD,
        help="CSV, Excel of Numbers, met één regel per inschrijving per studiejaar.",
    )


def _lees_data() -> pd.DataFrame:
    """Het geüploade bestand, of de demodata als er niets is geüpload."""
    bestand = st.session_state.get(UPLOAD)
    if bestand is None:
        return load(f"demo-{DEMO_PAD.stat().st_mtime_ns}", DEMO_PAD)
    return load(bestand.file_id, bestand.getvalue())


def setup() -> tuple:
    """Laad de data en toon de zijbalk met modelinstellingen."""
    try:
        df = _lees_data()
    except DataError as e:
        st.error(str(e))
        st.stop()
    except Exception:
        st.error(
            "Het bestand kan niet worden verwerkt. Controleer of het één regel per inschrijving "
            "per studiejaar bevat, met de kolommen zoals in de demodata."
        )
        st.stop()
    years = sorted(map(int, df.studiejaar.unique()))
    if len(years) < 6 or years != list(range(years[0], years[-1] + 1)):
        st.error(
            f"Het bestand bevat de studiejaren {', '.join(map(str, years))}. "
            "Nodig zijn minstens zes opeenvolgende studiejaren zonder gat."
        )
        st.stop()
    if st.session_state.get(UPLOAD) is None:
        st.sidebar.info("Synthetische demodata. Upload hierboven een eigen bestand.")
    st.sidebar.header("Modelinstellingen")
    # Widgetwaarden opnieuw toewijzen, zodat ze bewaard blijven bij wisselen van pagina.
    for key in ["variant", "train_start", "train_end", "method", "horizon", "corona_pct"]:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    variant = st.sidebar.selectbox(
        "Statusindeling", list(VARIANTEN), index=3, format_func=LABELS.get, key="variant"
    )
    # Minimaal drie trainingsjaren en één testjaar.
    start = st.sidebar.selectbox("Startjaar training", years[:-3], key="train_start")
    eindopties = [y for y in years[:-1] if y >= start + 2]
    standaard = min(max(years[-4], eindopties[0]), eindopties[-1])
    if st.session_state.get("train_end") not in eindopties:
        st.session_state["train_end"] = standaard
    eind = st.sidebar.selectbox("Eindjaar training", eindopties, key="train_end")
    train = [y for y in years if start <= y <= eind]
    test = [y for y in years if y > eind]
    model = st.sidebar.selectbox("Model", list(MODELS), format_func=MODELS.get, key="method")
    horizon = st.sidebar.slider("Prognosehorizon", 1, 5, 1, key="horizon")
    pct = st.sidebar.slider("Coronacorrectie (%)", 0, 5, 0, key="corona_pct")
    st.sidebar.caption(f"2020 → 2021: {100 + pct}% | 2021 → 2022: {100 - pct}%")
    st.sidebar.caption(f"Training {start}–{eind} | Test {test[0]}–{test[-1]}")
    st.sidebar.caption(
        f"{len(train) - 1} overgangsmatrices voor validatie. "
        "Definitieve prognose gebruikt alle jaren."
    )
    if len(train) < 4:
        st.sidebar.warning(
            "Slechts twee historische overgangen: trendmodellen zijn beperkt betrouwbaar."
        )
    return df, years, train, test, model, horizon, variant


@st.cache_data(show_spinner="Markov-model berekenen...")
def run(df, variant, train, targets, model, validation=False, corona=0):
    """``fit_predict`` met cache."""
    return fit_predict(df, variant, train, targets, model, validation, corona)


def calculate(df, variant, train, targets, model, validation=False):
    """``run`` met de coronacorrectie uit de zijbalk; toont een fout in plaats van te crashen."""
    try:
        return run(df, variant, train, targets, model, validation, st.session_state.corona_pct)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()


def validation(df, variant, train, test, group, all_variants=False) -> pd.DataFrame:
    """Werkelijk versus voorspeld voor alle modellen, en desgewenst alle indelingen."""
    rows = []
    for v in VARIANTEN if all_variants else [variant]:
        if not set(group).issubset(VARIANTEN[v]):
            continue
        for m in MODELS:
            try:
                f, e, _, r = run(df, v, train, test, m, True, st.session_state.corona_pct)
                d = compare_actual(df, f, e, test, group)
                d["Model"] = v + " / " + MODELS[m]
                rows.append(d)
            except ValueError as exc:
                st.warning(f"{v} / {MODELS[m]}: {exc}")
    if not rows:
        st.stop()
    return pd.concat(rows, ignore_index=True)


def chart(h: pd.DataFrame, f: pd.DataFrame, col: str) -> None:
    """Lijngrafiek met werkelijke aantallen en prognose."""
    # Maximaal zes historische studiejaren; alle prognosejaren behouden.
    jaren = sorted(h["Studiejaar"].dropna().unique())[-6:]
    h = h.loc[h["Studiejaar"].isin(jaren)].sort_values("Studiejaar").copy()
    f = f.sort_values("Studiejaar").copy()
    fig = go.Figure()
    fig.add_scatter(x=h.Studiejaar, y=h[col], name="Werkelijk", mode="lines+markers")
    z = pd.concat([h.tail(1), f])
    fig.add_scatter(
        x=z.Studiejaar, y=z[col], name="Prognose", mode="lines+markers", line={"dash": "dash"}
    )
    fig.update_layout(yaxis_title="Studenten", xaxis_title="Studiejaar")
    fig.update_xaxes(dtick=1)
    st.plotly_chart(fig, use_container_width=True)


def download(tables: dict[str, pd.DataFrame], name: str) -> None:
    """Downloadknop voor een Excel-bestand met een tabblad per tabel."""
    b = BytesIO()
    with pd.ExcelWriter(b, engine="openpyxl") as w:
        for k, v in tables.items():
            v.to_excel(w, sheet_name=k[:31], index=False)
    st.download_button("Download Excel", b.getvalue(), name + ".xlsx")


def notice(repairs: list) -> None:
    """Waarschuw als statussen zonder data een behoudstatus kregen."""
    if repairs:
        st.warning(
            f"{len(repairs)} model-statusrijen zonder bruikbare kansen kregen een "
            "behoudstatus als fallback. Zie Modeluitleg."
        )

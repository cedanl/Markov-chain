"""Gedeelde onderdelen van de app-pagina's: data laden, zijbalk, grafieken, downloads."""

import tomllib
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from markov_chain.analyse import (
    LABELS,
    MODELS,
    bereid_voor,
    filteropties,
    forecast_table,
    foutmarge_per_opleiding,
    groepsnaam,
    history,
    history_per_groep,
    indelingsgroep,
    lees_export,
    niet_meegeteld,
    sprongen,
)
from markov_chain.data_preparation import begindatum_betrouwbaar
from markov_chain.hierarchisch_model import VARIANTEN, compare_actual, fit_predict, stromen_voor
from markov_chain.inlezen import DataError
from markov_chain.synthetisch import DEMO_PAD

DATA = "data"  # gekozen databron: {"label", "sleutel", "bron"}
# Npuls-huisstijl; cli.py laadt hetzelfde bestand als Streamlit-thema.
THEMA = tomllib.loads((Path(__file__).parent / "npuls.toml").read_text())["theme"]
PALET = THEMA["chartCategoricalColors"]


FILTERS = ["uit_clusters", "uit_crebos"]


@st.cache_data(show_spinner="Studentdata inlezen...", max_entries=3)
def load_export(sleutel: str, _bron: Path | bytes) -> pd.DataFrame:
    """Lees het bestand; ``sleutel`` bepaalt wanneer opnieuw wordt ingelezen."""
    return lees_export(_bron)


@st.cache_data(max_entries=3)
def load_niet_meegeteld(sleutel: str, _bron: Path | bytes) -> str:
    """``niet_meegeteld`` met cache."""
    return niet_meegeteld(load_export(sleutel, _bron))


@st.cache_data(show_spinner="Studentdata bewerken...", max_entries=6)
def load(
    sleutel: str, _bron: Path | bytes, clusters: tuple = (), crebos: tuple = ()
) -> tuple[pd.DataFrame, int]:
    """Modelinvoer zonder de gekozen clusters en crebo's, en het aantal weggelaten studenten."""
    df, weg = bereid_voor(load_export(sleutel, _bron), clusters, crebos)
    years = sorted(map(int, df.studiejaar.unique()))
    if len(years) < 6 or years != list(range(years[0], years[-1] + 1)):
        raise DataError(
            f"De data bevat de studiejaren {', '.join(map(str, years))}. "
            "Nodig zijn minstens zes opeenvolgende studiejaren zonder gat."
        )
    return df, weg


def kies_data(label: str, sleutel: str, bron: Path | bytes) -> bool:
    """Lees de data in en onthoud de keuze; toont een melding als dat niet lukt."""
    try:
        load(sleutel, bron)
    except DataError as e:
        st.error(str(e))
        return False
    except Exception:
        st.error(
            "Het bestand kan niet worden verwerkt. Controleer of het één regel per inschrijving "
            "per studiejaar bevat, met de kolommen zoals in de demodata."
        )
        return False
    st.session_state[DATA] = {"label": label, "sleutel": sleutel, "bron": bron}
    for key in FILTERS:
        st.session_state.pop(key, None)
    st.session_state["naar_overzicht"] = True
    return True


def kies_demodata() -> bool:
    """Kies de synthetische demodata."""
    return kies_data("Synthetische demodata", f"demo-{DEMO_PAD.stat().st_mtime_ns}", DEMO_PAD)


def setup() -> tuple:
    """Haal de gekozen data op en toon de zijbalk met modelinstellingen."""
    keuze = st.session_state[DATA]
    # Widgetwaarden opnieuw toewijzen, zodat ze bewaard blijven bij wisselen van pagina.
    for key in [*FILTERS, "variant", "train_start", "train_end", "method", "horizon", "corona_pct"]:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    st.sidebar.caption(f"Data: {keuze['label']}")
    clusters, opleidingen = filteropties(load_export(keuze["sleutel"], keuze["bron"]))
    with st.sidebar.expander("Niet meetellen"):
        uit_clusters = st.multiselect(
            "Clusters", clusters, key="uit_clusters", placeholder="Alles telt mee"
        )
        uit_crebos = st.multiselect(
            "Opleidingen",
            list(opleidingen),
            format_func=opleidingen.get,
            key="uit_crebos",
            placeholder="Alles telt mee",
        )
    try:
        df, weg = load(keuze["sleutel"], keuze["bron"], tuple(uit_clusters), tuple(uit_crebos))
    except DataError as e:
        st.error(f"{e} Laat minder clusters of opleidingen weg.")
        st.stop()
    if melding := load_niet_meegeteld(keuze["sleutel"], keuze["bron"]):
        st.sidebar.warning(melding)
    if weg:
        st.sidebar.caption(f"Niet meegeteld: {weg:,} studenten over alle jaren".replace(",", "."))
    if not begindatum_betrouwbaar(df):
        st.sidebar.caption(
            "De begindatum lijkt per studiejaar opnieuw gezet. Daarom is niet te zien wie in het "
            "eerste datajaar nieuw was; dat jaar telt niet mee."
        )
    years = sorted(map(int, df.studiejaar.unique()))
    if st.session_state.get("train_start") not in years[:-3]:
        st.session_state.pop("train_start", None)
    st.sidebar.header("Modelinstellingen")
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
        # M5 telt stromen per opleiding en is daardoor niet te vergelijken met M1–M4.
        if not set(group).issubset(VARIANTEN[v]) or (v == "M5") != (variant == "M5"):
            continue
        for m in MODELS:
            try:
                f, e, _, r = run(df, v, train, test, m, True, st.session_state.corona_pct)
                d = compare_actual(stromen_voor(df, v), f, e, test, group)
                d["Model"] = v + " / " + MODELS[m]
                rows.append(d)
            except ValueError as exc:
                st.warning(f"{v} / {MODELS[m]}: {exc}")
    if not rows:
        st.stop()
    return pd.concat(rows, ignore_index=True)


STROMEN = ["Totaal", "Instroom", "Doorstroom", "Uitstroom"]


@st.cache_data(show_spinner="Foutmarge per opleiding berekenen...")
def foutmarge(df, start, test, model, corona) -> pd.DataFrame:
    """``foutmarge_per_opleiding`` met cache."""
    return foutmarge_per_opleiding(df, start, test, model, corona)


def marges(df, train, test, model) -> pd.DataFrame:
    """Foutmarge per opleiding over de testjaren uit de zijbalk; toont fouten als melding."""
    try:
        return foutmarge(df, train[0], test, model, st.session_state.corona_pct)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()


def groepsgrafiek(
    df: pd.DataFrame,
    years: list[int],
    f: pd.DataFrame,
    e: pd.DataFrame,
    variant: str,
    key: str,
    marge: pd.DataFrame | None = None,
) -> None:
    """Werkelijk en prognose met een lijn per groep van de gekozen indeling.

    Bij M4 kies je eerst een college; de lijnen zijn dan de niveaus binnen dat college.
    Bij M5 kies je een opleiding; ``marge`` (uit ``marges``) geeft dan een band om de
    prognose van het totaal.
    """
    group = indelingsgroep(variant)
    stroom = st.radio("Studentenstroom", STROMEN, horizontal=True, key=f"{key}_stroom")
    h = history_per_groep(stromen_voor(df, variant), years, group)
    p = forecast_table(f, e, group)
    if group == ["opleiding"]:
        opleiding = st.selectbox("Opleiding", sorted(h.opleiding.unique()), key=f"{key}_opleiding")
        h, p = h[h.opleiding.eq(opleiding)], p[p.opleiding.eq(opleiding)]
    if len(group) > 1:
        college = st.selectbox("College", sorted(h.college.unique()), key=f"{key}_college")
        h, p = h[h.college.eq(college)], p[p.college.eq(college)]
        group = [c for c in group if c != "college"]
    h = h.assign(Groep=groepsnaam(h, group))
    p = p.assign(Groep=groepsnaam(p, group))
    # Vaste kleur per groep, ook als een ander college minder niveaus heeft.
    alle = sorted(groepsnaam(df, group).unique())
    # Maximaal zes historische studiejaren; alle prognosejaren behouden.
    h = h[h.Studiejaar.isin(sorted(years)[-6:])]
    fig = go.Figure()
    for naam, hg in h.sort_values("Studiejaar").groupby("Groep"):
        kleur = PALET[alle.index(naam) % len(PALET)]
        fig.add_scatter(
            x=hg.Studiejaar,
            y=hg[stroom],
            name=naam,
            legendgroup=naam,
            mode="lines+markers",
            line={"color": kleur},
        )
        z = pd.concat([hg.tail(1), p[p.Groep.eq(naam)].sort_values("Studiejaar")])
        fig.add_scatter(
            x=z.Studiejaar,
            y=z[stroom],
            name=f"{naam} (prognose)",
            legendgroup=naam,
            showlegend=False,
            mode="lines+markers",
            line={"color": kleur, "dash": "dash"},
        )
        if marge is not None and stroom == "Totaal" and naam in set(marge.opleiding):
            m = marge.set_index("opleiding").loc[naam, "Foutmarge (studenten)"]
            # Geen marge op het laatste werkelijke jaar; de band opent vanaf daar.
            breedte = np.where(z.Studiejaar.gt(hg.Studiejaar.max()), m, 0)
            fig.add_scatter(
                x=[*z.Studiejaar, *z.Studiejaar[::-1]],
                y=[*(z[stroom] + breedte), *(z[stroom] - breedte).clip(lower=0)[::-1]],
                mode="lines",
                fill="toself",
                fillcolor=kleur,
                opacity=0.15,
                line={"width": 0},
                name=f"Foutmarge ± {m:.1f}",
                hoverinfo="skip",
            )
    fig.update_layout(yaxis_title="Studenten", xaxis_title="Studiejaar")
    fig.update_xaxes(dtick=1)
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Doorgetrokken lijn: werkelijk. Stippellijn: prognose."
        + (
            " Band: hoe ver de prognose van het totaal er in de testjaren gemiddeld naast zat."
            if marge is not None
            else ""
        )
    )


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
            f"Voor {len(repairs)} {'status' if len(repairs) == 1 else 'statussen'} zijn in de "
            "trainjaren geen overgangen te zien. Het model neemt aan dat die studenten in "
            "dezelfde status blijven. Zie Modeluitleg."
        )


def sprongcontrole(df, years, f, e, variant) -> None:
    """Waarschuw bij een prognose die meer dan 20% afwijkt van het jaar ervoor."""
    # Bij M5 tellen instroom en uitstroom wissels tussen opleidingen mee; de historie niet.
    stromen = ["Totaal"] if variant == "M5" else STROMEN
    s = sprongen(history(df, years), forecast_table(f, e), stromen)
    if s.empty:
        return
    st.warning(
        "De prognose verandert in een jaar meer dan 20%. Controleer of dat klopt: "
        + "; ".join(
            f"{r.Stroom} {r.Studiejaar}: {r['Verandering (%)']:+.0f}%" for _, r in s.iterrows()
        )
        + "."
    )

"""Data laden, tabellen en foutmaten voor de app, zonder Streamlit."""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from markov_chain.data_preparation import (
    begindatum_betrouwbaar,
    controleer_kolommen,
    koppel_opleidingsnaam,
    lees_crebotabel,
    onbruikbare_regels,
    prepare_student_data,
    sluit_uit,
)
from markov_chain.hierarchisch_model import VARIANTEN, fit_predict, prepare_hierarchy
from markov_chain.inlezen import lees_bestand
from markov_chain.markov_preparation import prepare_markov_data

MODELS = {
    "regressie": "Lineaire regressie",
    "exponential_smoothing": "Exponential smoothing",
    "stationair": "Stationair",
    "gewogen_stationair": "Gewogen gemiddelde",
    "laatste_jaar": "Laatste jaar",
    "moving_average": "Moving average (3)",
}
LABELS = {
    "M1": "M1 – Instelling",
    "M2": "M2 – Niveau × jaar",
    "M3": "M3 – College × jaar",
    "M4": "M4 – College × niveau × jaar",
    "M5": "M5 – Opleiding × jaar",
}


def lees_export(bron: Path | bytes) -> pd.DataFrame:
    """Lees een bronexport (pad of geüpload bestand) en controleer de kolommen.

    Raises:
        DataError: Met een Nederlandse melding als het bestand niet bruikbaar is.
    """
    return controleer_kolommen(lees_bestand(bron))


def bereid_voor(
    export: pd.DataFrame, clusters: Sequence[str] = (), crebos: Sequence[int] = ()
) -> tuple[pd.DataFrame, int]:
    """Bewerk een export tot de invoer van het model, zonder de gekozen clusters en crebo's.

    Is de begindatum niet betrouwbaar, dan is niet te zien wie in het eerste datajaar nieuw
    was. Dat jaar dient dan alleen om instroom en doorstroom van het tweede jaar te bepalen
    en valt daarna weg.

    Returns:
        De modelinvoer en het aantal studenten met weggelaten inschrijvingen.

    Raises:
        DataError: Als er na het weglaten geen bruikbare inschrijving overblijft.
    """
    export, weg = sluit_uit(export, clusters, crebos)
    df = prepare_hierarchy(prepare_markov_data(prepare_student_data(export, lees_crebotabel())))
    if not begindatum_betrouwbaar(df):
        df = df[df.studiejaar.gt(df.studiejaar.min())].reset_index(drop=True)
    return df, weg


def niet_meegeteld(export: pd.DataFrame) -> str:
    """Zin over de inschrijvingen die niet meetellen, of leeg als alles meetelt."""
    redenen = onbruikbare_regels(export)
    if not redenen:
        return ""

    def getal(n: int) -> str:
        return f"{n:,}".replace(",", ".")

    totaal = sum(redenen.values())
    delen = ", ".join(f"{getal(n)} {reden}" for reden, n in redenen.items())
    woord = "inschrijving telt" if totaal == 1 else "inschrijvingen tellen"
    return f"{getal(totaal)} {woord} niet mee: {delen}."


def laad_studentdata(bron: Path | bytes) -> pd.DataFrame:
    """Lees een bronexport en bewerk die tot de invoer van het model, zonder iets weg te laten."""
    return bereid_voor(lees_export(bron))[0]


def filteropties(export: pd.DataFrame) -> tuple[list[str], dict[int, str]]:
    """Clusters en opleidingen in de export, om te kiezen wat niet meetelt."""
    clusters = sorted(export.Cluster.dropna().astype(str).unique())
    opleidingen = (
        koppel_opleidingsnaam(export[["crebo"]].drop_duplicates(), lees_crebotabel())
        .dropna(subset=["crebo"])
        .sort_values("opleiding")
    )
    return clusters, dict(zip(opleidingen.crebo.astype(int), opleidingen.opleiding, strict=True))


def history(df: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    """Werkelijke aantallen per studiejaar; uitstroom telt bij het jaar na vertrek."""
    h = (
        df.groupby("studiejaar")
        .agg(
            Instroom=("instroom", "sum"),
            Doorstroom=("doorstroom", "sum"),
            Totaal=("student_id", "size"),
        )
        .reindex(years, fill_value=0)
    )
    h["Uitstroom"] = (
        df.groupby("studiejaar")
        .uitstroom.sum()
        .rename(index=lambda y: y + 1)
        .reindex(years, fill_value=0)
    )
    h.loc[years[0], "Uitstroom"] = np.nan
    return h.rename_axis("Studiejaar").reset_index()


def forecast_table(
    f: pd.DataFrame, e: pd.DataFrame, group: list[str] | None = None
) -> pd.DataFrame:
    """Voorspelde aantallen en uitstroom per studiejaar, eventueel per groep."""
    keys = ["Studiejaar"] + (group or [])
    return (
        f.groupby(keys)[["Totaal", "Instroom", "Doorstroom"]]
        .sum()
        .join(e.groupby(keys).Uitstroom.sum(), how="outer")
        .fillna(0)
        .reset_index()
    )


def sprongen(
    h: pd.DataFrame, p: pd.DataFrame, stromen: list[str], grens: float = 20
) -> pd.DataFrame:
    """Prognosejaren waarin een stroom meer dan ``grens`` procent verandert.

    Het eerste prognosejaar wordt vergeleken met het laatste bekende jaar, elk volgend
    jaar met het jaar ervoor.

    Args:
        h: Werkelijke aantallen, uitvoer van ``history``.
        p: Voorspelde aantallen, uitvoer van ``forecast_table`` zonder groep.
        stromen: Te controleren kolommen, bijvoorbeeld Totaal en Instroom.
        grens: Grootste toegestane verandering in procenten.

    Returns:
        Per sprong het studiejaar, de stroom, het aantal ervoor en erna en de
        verandering in procenten.
    """
    reeks = pd.concat([h.iloc[[-1]], p]).set_index("Studiejaar")[stromen]
    voor = reeks.shift().iloc[1:]
    na = reeks.iloc[1:]
    verandering = 100 * (na - voor) / voor.replace(0, np.nan)
    t = pd.DataFrame(
        {
            "Vorig jaar": voor.stack(),
            "Prognose": na.stack(),
            "Verandering (%)": verandering.stack(),
        }
    )
    t = t[t["Verandering (%)"].abs().gt(grens)]
    return t.rename_axis(["Studiejaar", "Stroom"]).reset_index()


def groups(variant: str) -> dict[str, list[str]]:
    """Rapportageniveaus die bij een statusindeling passen."""
    g = {"Instelling": []}
    for c in ["college", "niveau", "opleiding"]:
        if c in VARIANTEN[variant]:
            g[c.capitalize()] = [c]
    if {"college", "niveau"}.issubset(VARIANTEN[variant]):
        g["College × niveau"] = ["college", "niveau"]
    return g


def indelingsgroep(variant: str) -> list[str]:
    """Kolommen van de fijnste groep bij een indeling: [] voor M1, [college, niveau] voor M4."""
    return list(groups(variant).values())[-1]


def groepsnaam(d: pd.DataFrame, group: list[str]) -> pd.Series:
    """Naam per regel van de groep, bijvoorbeeld "College Zorg / Niveau4"."""
    if not group:
        return pd.Series("Instelling", index=d.index)
    return d[group].astype(str).agg(" / ".join, axis=1)


def history_per_groep(df: pd.DataFrame, years: list[int], group: list[str]) -> pd.DataFrame:
    """Werkelijke aantallen per studiejaar per groep, met de groepskolommen erbij."""
    if not group:
        return history(df, years)
    delen = [
        history(d, years).assign(**dict(zip(group, k, strict=True))) for k, d in df.groupby(group)
    ]
    return pd.concat(delen, ignore_index=True)


def foutmarge_per_opleiding(
    df: pd.DataFrame, start: int, test: list[int], methode: str, corona: float = 0
) -> pd.DataFrame:
    """Hoe ver de prognose per opleiding er in eerdere jaren naast zat.

    Voor elk testjaar voorspelt M5 dat jaar met de jaren vanaf ``start`` ervoor, zoals een
    echte prognose: zonder de werkelijke instroom te kennen.

    Returns:
        Per opleiding de gemiddelde afwijking van het totaal in studenten en de som van de
        afwijkingen als percentage van de werkelijke aantallen.
    """
    rijen = []
    for y in test:
        f, _, _, _ = fit_predict(df, "M5", list(range(start, y)), [y], methode, False, corona)
        voorspeld = f.groupby("opleiding").Totaal.sum()
        werkelijk = df[df.studiejaar.eq(y)].groupby("opleiding").size()
        voorspeld, werkelijk = voorspeld.align(werkelijk, fill_value=0)
        rijen.append(
            pd.DataFrame({"Werkelijk": werkelijk, "Afwijking": (voorspeld - werkelijk).abs()})
        )
    t = pd.concat(rijen).rename_axis("opleiding").groupby("opleiding")
    som = t.sum()
    return pd.DataFrame(
        {
            "Foutmarge (studenten)": t.Afwijking.mean(),
            "Foutmarge (%)": 100 * som.Afwijking / som.Werkelijk.replace(0, np.nan),
        }
    ).reset_index()


def metrics(d: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Foutmaten (MAE, RMSE, MAPE, WAPE e.d.) per combinatie van ``keys``."""
    rows = []
    for k, g in d.groupby(keys):
        e = g.Verschil
        k = k if isinstance(k, tuple) else (k,)
        werkelijk = g.Werkelijk.sum()
        voorspeld = g.Voorspeld.sum()
        mse = (e**2).mean()
        rows.append(
            dict(zip(keys, k))
            | {
                "Werkelijk": werkelijk,
                "Voorspeld": voorspeld,
                "Verschil": e.sum(),
                "Absoluut totaalverschil": abs(e.sum()),
                "Verschil %": 100 * e.sum() / werkelijk if werkelijk else np.nan,
                "Som absolute fouten": e.abs().sum(),
                "MAE": e.abs().mean(),
                "MSE": mse,
                "RMSE": np.sqrt(mse),
                "MAPE": g["Fout %"].abs().mean(),
                "WAPE": 100 * e.abs().sum() / werkelijk if werkelijk else np.nan,
            }
        )
    return pd.DataFrame(rows)

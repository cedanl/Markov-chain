"""Markov-model met vijf statusindelingen (M1–M5) en zes schattingsmethoden."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from statsmodels.tsa.holtwinters import ExponentialSmoothing

VARIANTEN = {
    "M1": ["instellingsjaar"],
    "M2": ["niveau", "jaar"],
    "M3": ["college", "collegejaar"],
    "M4": ["college", "niveau", "jaar"],
    "M5": ["opleiding", "opleidingsjaar"],
}
EXIT = ("uitstroom",)


def corona_weights(years: list[int], correction: float = 0) -> np.ndarray:
    """Gewicht per overgangsjaar: 2020 omhoog en 2021 omlaag met ``correction`` procent."""
    if not 0 <= correction <= 5:
        raise ValueError("Coronacorrectie moet tussen 0 en 5% liggen.")
    years = np.asarray(years)
    return 1 + np.where(
        years == 2020, correction / 100, np.where(years == 2021, -correction / 100, 0.0)
    )


def _jaar_in(d: pd.DataFrame, kolom: str) -> pd.Series:
    """Jaar binnen een college of opleiding; begint opnieuw bij instroom of een wissel."""
    start = d.instroom.eq(1) | d[kolom].ne(d.groupby("student_id")[kolom].shift())
    periode = d.groupby([d.student_id, start.groupby(d.student_id).cumsum()])
    jaar = periode.cumcount() + 1 + periode.jaren_voor_data.transform("first")
    return jaar.map(lambda x: str(x) if x <= 5 else ">5")


def stromen_per_opleiding(df: pd.DataFrame) -> pd.DataFrame:
    """Instroom, doorstroom en uitstroom gezien vanuit de opleiding (M5).

    Een student die van opleiding wisselt, telt als uitstroom bij de oude en als instroom
    bij de nieuwe opleiding.
    """
    d = df.sort_values(["student_id", "studiejaar"]).reset_index(drop=True)
    g = d.groupby("student_id")
    wissel_in = g.studiejaar.shift().eq(d.studiejaar - 1) & g.opleiding.shift().ne(d.opleiding)
    wissel_uit = g.studiejaar.shift(-1).eq(d.studiejaar + 1) & g.opleiding.shift(-1).ne(d.opleiding)
    d["instroom"] = (d.instroom.eq(1) | wissel_in).astype(int)
    d["doorstroom"] = 1 - d.instroom
    d["uitstroom"] = (d.uitstroom.eq(1) | wissel_uit).astype(int)
    return d


def stromen_voor(df: pd.DataFrame, variant: str) -> pd.DataFrame:
    """De stromen zoals de indeling ze telt: per opleiding bij M5, anders per instelling."""
    return stromen_per_opleiding(df) if variant == "M5" else df


def prepare_hierarchy(df: pd.DataFrame) -> pd.DataFrame:
    """Voeg de kolommen toe die de indelingen M1–M5 gebruiken."""
    d = df.copy().sort_values(["student_id", "studiejaar"]).reset_index(drop=True)
    for col in ["college", "niveau", "status"]:
        d[col] = (
            d[col]
            .astype("string")
            .fillna("Onbekend")
            .str.strip()
            .replace("", "Onbekend")
            .astype(str)
        )
    d["instellingsjaar"] = d.jaar_in_groep.map(
        lambda x: "Onbekend" if pd.isna(x) else str(int(x)) if x <= 5 else ">5"
    )
    d["jaar"] = d["status"]
    d["collegejaar"] = _jaar_in(d, "college")
    d["opleidingsjaar"] = _jaar_in(d, "opleiding")
    g = d.groupby("student_id")
    consecutive = g.studiejaar.shift(-1).eq(d.studiejaar + 1)
    for col in ["college", "niveau"]:
        d["volgend_" + col] = g[col].shift(-1).where(consecutive)
    d["collegewissel"] = consecutive & d.college.ne(d.volgend_college)
    huidig = pd.to_numeric(d.niveau.str.extract(r"([1-4])", expand=False), errors="coerce")
    volgend = pd.to_numeric(d.volgend_niveau.str.extract(r"([1-4])", expand=False), errors="coerce")
    d["opstroom"] = consecutive & huidig.lt(volgend)
    d["afstroom"] = consecutive & huidig.gt(volgend)
    return d


def states(d: pd.DataFrame, variant: str) -> pd.Series:
    """Status per regel voor indeling ``variant``, met nieuw of bestaand als laatste deel."""
    cols = VARIANTEN[variant]
    return pd.Series(
        [
            tuple(x) + (("nieuw" if n else "bestaand"),)
            for x, n in zip(d[cols].itertuples(index=False, name=None), d.instroom)
        ],
        index=d.index,
    )


def fit_predict(
    df: pd.DataFrame,
    variant: str,
    train: list[int],
    targets: list[int],
    methode: str = "stationair",
    validation: bool = False,
    corona: float = 0,
) -> tuple[pd.DataFrame, pd.DataFrame, dict, dict]:
    """Schat overgangskansen op de trainjaren en voorspel de doeljaren.

    Bij M5 rekent het model per opleiding apart en telt de uitkomsten op; een wissel van
    opleiding is uitstroom bij de oude en instroom bij de nieuwe opleiding. De
    overgangsmatrices zijn dan per doeljaar een dict van opleiding naar matrix.

    Args:
        df: Uitvoer van ``prepare_hierarchy``.
        variant: Statusindeling, ``M1`` t/m ``M5``.
        train: Opeenvolgende trainjaren; overgangen tot en met het laatste trainjaar.
        targets: Doeljaren direct na het laatste trainjaar.
        methode: Schattingsmethode, een sleutel uit ``analyse.MODELS``.
        validation: Werkelijke instroom van de doeljaren gebruiken (validatie) in plaats
            van de instroom van het laatste trainjaar te herhalen (prognose).
        corona: Coronacorrectie in procenten (0–5).

    Returns:
        Voorspelde aantallen per status, voorspelde uitstroom per status, de
        overgangsmatrix per doeljaar en de ingrepen: ``behoud`` (statussen die een
        behoudstatus kregen), ``geschat`` (kansen geschat met een trend) en
        ``afgekapt`` (daarvan buiten 0–1, teruggezet naar 0 of 1).
    """
    train, targets = sorted(train), sorted(targets)
    if variant != "M5":
        return _fit_predict(df, variant, train, targets, methode, validation, corona)
    _controleer_jaren(train, targets)
    delen = []
    for opleiding, g in stromen_per_opleiding(df).groupby("opleiding"):
        nodig = g.studiejaar.isin(train) | (
            validation & g.studiejaar.isin(targets) & g.instroom.eq(1)
        )
        if nodig.any():
            delen.append(
                (opleiding, _fit_predict(g, variant, train, targets, methode, validation, corona))
            )
    if not delen:
        raise ValueError("Geen opleidingen met studenten in de trainjaren.")
    f = pd.concat([r[0] for _, r in delen], ignore_index=True)
    e = pd.concat([r[1] for _, r in delen], ignore_index=True)
    matrices = {y: {o: r[2][y] for o, r in delen} for y in targets}
    ingrepen = {
        "behoud": [s for _, r in delen for s in r[3]["behoud"]],
        "geschat": sum(r[3]["geschat"] for _, r in delen),
        "afgekapt": sum(r[3]["afgekapt"] for _, r in delen),
    }
    return f, e, matrices, ingrepen


def _controleer_jaren(train: list[int], targets: list[int]) -> None:
    if (
        len(train) < 3
        or train != list(range(train[0], train[-1] + 1))
        or targets != list(range(train[-1] + 1, train[-1] + 1 + len(targets)))
    ):
        raise ValueError(
            "Minimaal drie opeenvolgende trainingsjaren en aansluitende doeljaren vereist."
        )


def _fit_predict(
    df: pd.DataFrame,
    variant: str,
    train: list[int],
    targets: list[int],
    methode: str,
    validation: bool,
    corona: float,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[int, pd.DataFrame], dict]:
    """``fit_predict`` voor één indeling op alle rijen van ``df``."""
    _controleer_jaren(train, targets)
    d = prepare_hierarchy(df)
    d["s"] = states(d, variant)
    g = d.groupby("student_id")
    d["next"] = g.s.shift(-1)
    d.loc[~g.studiejaar.shift(-1).eq(d.studiejaar + 1), "next"] = None
    d.loc[d.uitstroom.eq(1), "next"] = pd.Series(
        [EXIT] * int(d.uitstroom.sum()), index=d.index[d.uitstroom.eq(1)], dtype=object
    )
    observed = set(d.loc[d.studiejaar.isin(train), "s"])
    # Known intake is an explicit input, including previously unseen groups.
    if validation:
        observed |= set(d.loc[d.studiejaar.isin(targets) & d.instroom.eq(1), "s"])
    ss = sorted(observed | {s[:-1] + ("bestaand",) for s in observed}) + [EXIT]
    ix = {s: i for i, s in enumerate(ss)}
    n = len(ss)
    ex = n - 1
    new = np.array([s[-1] == "nieuw" for s in ss])
    counts = []
    for y in train[:-1]:
        a = np.zeros((n, n))
        rows = d[d.studiejaar.eq(y)]
        for s, t in zip(rows.s, rows.next):
            if s in ix and t in ix:
                a[ix[s], ix[t]] += 1
        counts.append(a)
    counts = np.array(counts)
    years = np.array(train[:-1])
    w = corona_weights(years, corona)
    if not w.any():
        raise ValueError("Geen overgangsjaren met positief gewicht.")
    weighted = counts * w[:, None, None]
    pooled = weighted.sum(axis=0)

    def normalize(a):
        a = np.maximum(np.nan_to_num(a), 0)
        a[:, new] = 0
        a[ex, :] = 0
        a[ex, ex] = 1
        for i, s in enumerate(ss[:-1]):
            if not a[i].sum():
                a[i, ix[s[:-1] + ("bestaand",)]] = 1
        return a / a.sum(axis=1, keepdims=True)

    base = normalize(pooled)
    ingrepen = {
        "behoud": [s for i, s in enumerate(ss[:-1]) if not pooled[i].sum()],
        "geschat": 0,
        "afgekapt": 0,
    }
    den = counts.sum(axis=2)
    probs = np.divide(
        counts, den[:, :, None], out=np.full_like(counts, np.nan), where=den[:, :, None] > 0
    )

    def matrix(y):
        weights = w.copy()
        if methode == "gewogen_stationair":
            weights *= 0.75 ** (years[-1] - years)
        if methode == "laatste_jaar":
            weights[np.arange(len(w)) != np.flatnonzero(w > 0)[-1]] = 0
        if methode == "moving_average":
            weights[~np.isin(np.arange(len(w)), np.flatnonzero(w > 0)[-3:])] = 0
        a = (counts * weights[:, None, None]).sum(axis=0)
        p = normalize(a)
        missing = (a).sum(axis=1) == 0
        p[missing] = base[missing]
        if methode in ("regressie", "exponential_smoothing"):
            for i, j in zip(*np.where(pooled > 0)):
                z = probs[:, i, j]
                mask = np.isfinite(z) & (w > 0)
                x = years[mask]
                z = z[mask]
                ww = w[mask]
                if len(z) < 3 or np.allclose(z, z[0]):
                    continue
                if methode == "regressie":
                    pred = (
                        LinearRegression()
                        .fit(x[:, None], z, sample_weight=ww)
                        .predict([[y - 1]])[0]
                    )
                else:
                    # Adjust deviations around weighted mean; not native observation weighting.
                    center = np.average(z, weights=ww)
                    z = np.clip(center + ww * (z - center), 0, 1)
                    if not np.all(np.diff(x) == 1):
                        continue
                    try:
                        pred = (
                            ExponentialSmoothing(
                                z, trend="add", damped_trend=True, initialization_method="estimated"
                            )
                            .fit()
                            .forecast(y - 1 - x[-1])[-1]
                        )
                    except (ValueError, RuntimeError, ArithmeticError):
                        continue
                ingrepen["geschat"] += 1
                ingrepen["afgekapt"] += int(not 0 <= pred <= 1)
                p[i, j] = np.clip(pred, 0, 1)
        p = np.clip(np.nan_to_num(p), 0, 1)
        p[:, new] = 0
        p[ex, :] = 0
        p[ex, ex] = 1
        empty = p.sum(axis=1) == 0
        p[empty] = base[empty]
        return normalize(p)

    def vector(y, intake=False):
        rows = d[d.studiejaar.eq(y)]
        rows = rows[rows.instroom.eq(1)] if intake else rows
        v = np.zeros(n)
        for s, c in rows.s.value_counts().items():
            v[ix[s]] = c
        return v

    v = vector(train[-1])
    results = []
    matrices = {}
    exits = []
    for y in targets:
        p = matrix(y)
        v[ex] = 0
        for i, s in enumerate(ss[:-1]):
            exits.append({"Studiejaar": y, "Status": s, "Uitstroom": v[i] * p[i, ex]})
        v = v @ p + vector(y if validation else train[-1], True)
        matrices[y] = pd.DataFrame(
            p, index=[" | ".join(s) for s in ss], columns=[" | ".join(s) for s in ss]
        )
        for s, a in zip(ss[:-1], v[:-1]):
            results.append(
                {
                    "Studiejaar": y,
                    **dict(zip(VARIANTEN[variant], s[:-1])),
                    "Status": " | ".join(s),
                    "Instroom": a if s[-1] == "nieuw" else 0.0,
                    "Doorstroom": a if s[-1] == "bestaand" else 0.0,
                    "Totaal": a,
                }
            )
    e = pd.DataFrame(exits)
    for k, col in enumerate(VARIANTEN[variant]):
        e[col] = e.Status.map(lambda s: s[k])
    e["Status"] = e.Status.map(lambda s: " | ".join(s))
    return pd.DataFrame(results), e, matrices, ingrepen


def compare_actual(
    df: pd.DataFrame,
    forecast: pd.DataFrame,
    exits: pd.DataFrame,
    targets: list[int],
    group: list[str],
) -> pd.DataFrame:
    """Zet voorspelde doorstroom en uitstroom naast de werkelijke aantallen per groep."""
    d = prepare_hierarchy(df)
    keys = ["Studiejaar"] + group
    a = (
        d[d.studiejaar.isin(targets)]
        .rename(
            columns={"studiejaar": "Studiejaar", "instroom": "Instroom", "doorstroom": "Doorstroom"}
        )
        .copy()
    )
    a["Totaal"] = 1
    a = a.groupby(keys)[["Instroom", "Doorstroom", "Totaal"]].sum()
    e = d[d.uitstroom.eq(1)].copy()
    e["Studiejaar"] = e.studiejaar + 1
    a = a.join(
        e[e.Studiejaar.isin(targets)].groupby(keys).size().rename("Uitstroom"), how="outer"
    ).fillna(0)
    p = (
        forecast.groupby(keys)[["Instroom", "Doorstroom", "Totaal"]]
        .sum()
        .join(exits.groupby(keys).Uitstroom.sum(), how="outer")
        .fillna(0)
    )
    a, p = a.align(p, join="outer", fill_value=0)
    rows = []
    for col in ["Doorstroom", "Uitstroom"]:
        t = pd.DataFrame({"Werkelijk": a[col], "Voorspeld": p[col]}).reset_index()
        t["Onderdeel"] = col
        rows.append(t)
    r = pd.concat(rows, ignore_index=True)
    r["Verschil"] = r.Voorspeld - r.Werkelijk
    r["Fout %"] = 100 * r.Verschil / r.Werkelijk.replace(0, np.nan)
    return r

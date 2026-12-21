"""Statussen per niveau voor het Markov-model."""

import pandas as pd

JAAR_GRENZEN = {"Niveau1": 2, "Niveau2": 2, "Niveau3": 3, "Niveau4": 5}


def prepare_markov_data(data: pd.DataFrame) -> pd.DataFrame:
    """Bepaal per student per jaar het traject binnen een niveau en de Markov-status.

    Args:
        data: Uitvoer van ``prepare_student_data``.

    Returns:
        Data met status (bijvoorbeeld ``jaar_2`` of ``jaar_>3``), markov_status en de
        status in het volgende jaar.
    """
    df = (
        data.copy()
        .sort_values(["student_id", "studiejaar"])
        .drop_duplicates(["student_id", "studiejaar"])
        .reset_index(drop=True)
    )
    prev = df.groupby("student_id").niveau.shift()
    df["nieuw_traject"] = (df.instroom.eq(1) | prev.isna() | df.niveau.ne(prev)).astype(int)
    df["traject_id"] = df.groupby("student_id").nieuw_traject.cumsum()
    traject = df.groupby(["student_id", "traject_id"])
    df["jaar_in_traject"] = traject.cumcount() + 1 + traject.jaren_voor_data.transform("first")
    grens = df.niveau.map(JAAR_GRENZEN)
    df["status"] = "jaar_" + df.jaar_in_traject.astype(str)
    mask = df.jaar_in_traject.gt(grens)
    df.loc[mask, "status"] = "jaar_>" + grens[mask].astype(str)
    df["markov_status"] = df.niveau + "_" + df.status
    df.loc[df.instroom.eq(1), "markov_status"] += "_nieuw"
    g = df.groupby("student_id")
    for col in ["studiejaar", "niveau", "traject_id", "status", "markov_status"]:
        df["volgende_" + col] = g[col].shift(-1)
    df.loc[
        df.volgende_studiejaar.ne(df.studiejaar + 1), ["volgende_status", "volgende_markov_status"]
    ] = None
    df.loc[df.uitstroom.eq(1), ["volgende_status", "volgende_markov_status"]] = "uitstroom"
    return df

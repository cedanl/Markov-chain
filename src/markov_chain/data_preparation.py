"""Opschonen van de bronexport van een instelling."""

from importlib.resources import files
from pathlib import Path

import pandas as pd

CREBO_PAD = Path(str(files("markov_chain.metadata") / "crebokoppeltabel.xlsx"))
CREBO_KOLOMMEN = [
    "crebo",
    "hoofdgroep",
    "subgroep",
    "niveau_beroep",
    "techniek_indicatie",
    "sectorkamer",
]


def hernoem_crebotabel(crebo_data: pd.DataFrame) -> pd.DataFrame:
    """Geef de kolommen van de crebo-koppeltabel korte namen."""
    c = crebo_data.copy()
    c.columns = c.columns.str.strip()
    return c.rename(
        columns={
            "opleidingscode (crebo)": "crebo",
            "hoofdgroep (gebaseerd op domein+, 24-25)": "hoofdgroep",
            "techniek indicatie": "techniek_indicatie",
            "niveau beroep": "niveau_beroep",
        }
    )


def lees_crebotabel(pad: Path = CREBO_PAD) -> pd.DataFrame:
    """Lees de meegeleverde crebo-koppeltabel."""
    return hernoem_crebotabel(pd.read_excel(pad))


def prepare_student_data(student_data: pd.DataFrame, crebo_data: pd.DataFrame) -> pd.DataFrame:
    """Maak van een bronexport één regel per student per studiejaar.

    Een student telt mee als een inschrijving loopt op 1 oktober. Per regel komen
    instroom, doorstroom en uitstroom erbij.

    Args:
        student_data: Bronexport, één regel per inschrijving per studiejaar.
        crebo_data: Crebo-koppeltabel.

    Returns:
        Opgeschoonde data met de kolommen instroom, doorstroom, uitstroom en jaar_in_groep.
    """
    df = student_data.copy().rename(
        columns={
            "Deelnemernummer": "student_id",
            "Volgnummer": "volgnummer",
            "Studiejaar": "studiejaar",
            "Deelnemer_geslacht": "geslacht",
            "Leerweg": "leerweg_inschrijving",
            "College": "college",
            "Cluster": "cluster",
        }
    )
    c = hernoem_crebotabel(crebo_data)[CREBO_KOLOMMEN].drop_duplicates()
    if c.crebo.duplicated().any():
        raise ValueError("CREBO-koppeltabel bevat meerdere verschillende regels per crebo.")
    df = df.merge(c, on="crebo", how="left", validate="many_to_one")
    df = df.loc[df.cluster.ne("Cluster Techniek") & df.crebo.ne(99999)].copy()
    for col in ["begindatum", "einddatum"]:
        df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed", dayfirst=True)
    df["studiejaar"] = pd.to_numeric(df.studiejaar.astype(str).str[:4], errors="coerce")
    df["geslaagd"] = pd.to_numeric(df.geslaagd, errors="coerce")
    df = df.dropna(subset=["student_id", "studiejaar", "begindatum", "niveau"]).copy()
    df["studiejaar"] = df.studiejaar.astype(int)
    df["niveau"] = "Niveau" + df.niveau.astype(str).str.extract(r"([1-4])", expand=False)
    df = df[df.niveau.isin(["Niveau1", "Niveau2", "Niveau3", "Niveau4"])].copy()
    df["peildatum"] = pd.to_datetime(df.studiejaar.astype(str) + "-10-01")
    df = df[
        (df.begindatum <= df.peildatum) & (df.einddatum.isna() | (df.einddatum > df.peildatum))
    ].copy()
    df = (
        df.sort_values(
            ["student_id", "studiejaar", "okt_uniek_verbintenis", "begindatum", "volgnummer"]
        )
        .drop_duplicates(["student_id", "studiejaar"], keep="last")
        .reset_index(drop=True)
    )
    g = df.groupby("student_id").studiejaar
    prev = g.shift()
    nxt = g.shift(-1)
    df["instroom"] = (prev.isna() | ((df.studiejaar - prev) > 1)).astype(int)
    df["doorstroom"] = ((df.studiejaar - prev) == 1).astype(int)
    df["uitstroom"] = (
        (nxt.isna() | ((nxt - df.studiejaar) > 1)) & (df.studiejaar < df.studiejaar.max())
    ).astype(int)
    df["instroomgroep"] = df.groupby("student_id").instroom.cumsum()
    df["jaar_in_groep"] = df.groupby(["student_id", "instroomgroep"]).cumcount() + 1
    return df

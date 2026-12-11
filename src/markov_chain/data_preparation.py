"""Opschonen van de bronexport van een instelling."""

from importlib.resources import files
from pathlib import Path

import pandas as pd

CREBO_PAD = Path(str(files("markov_chain.metadata") / "crebokoppeltabel.xlsx"))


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
            "opleidingsnaam (crebonaam)": "opleidingsnaam",
        }
    )


def koppel_opleidingsnaam(df: pd.DataFrame, crebo_data: pd.DataFrame) -> pd.DataFrame:
    """Zet de opleidingsnaam uit de koppeltabel bij elke inschrijving.

    Crebo's als tekst en als getal koppelen gelijk. Staat een crebo meer dan eens in de
    koppeltabel, dan telt de eerste regel. Een crebo die niet in de tabel staat krijgt
    "Onbekende opleiding" als naam.

    Args:
        df: Inschrijvingen met een kolom crebo.
        crebo_data: Crebo-koppeltabel met korte kolomnamen.

    Returns:
        ``df`` met crebo als getal en de kolommen opleidingsnaam en opleiding ("naam (crebo)").
    """
    c = crebo_data[["crebo", "opleidingsnaam"]].assign(
        crebo=lambda t: pd.to_numeric(t.crebo, errors="coerce").astype("Int64")
    )
    namen = c.dropna(subset=["crebo"]).drop_duplicates("crebo").set_index("crebo").opleidingsnaam
    crebo = pd.to_numeric(df.crebo, errors="coerce").astype("Int64")
    naam = crebo.map(namen).fillna("Onbekende opleiding")
    return df.assign(
        crebo=crebo,
        opleidingsnaam=naam,
        opleiding=naam + " (" + crebo.astype("string").fillna("geen crebo") + ")",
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
        crebo_data: Crebo-koppeltabel, voor de opleidingsnaam.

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
    df = koppel_opleidingsnaam(df, hernoem_crebotabel(crebo_data))
    df = df.loc[df.cluster.ne("Cluster Techniek") & df.crebo.ne(99999).fillna(True)].copy()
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

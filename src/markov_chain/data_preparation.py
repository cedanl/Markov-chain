"""Opschonen van de bronexport van een instelling."""

from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path

import pandas as pd

from markov_chain.inlezen import DataError

CREBO_PAD = Path(str(files("markov_chain.metadata") / "crebokoppeltabel.xlsx"))
VERPLICHTE_KOLOMMEN = [
    "Studiejaar",
    "Deelnemernummer",
    "begindatum",
    "einddatum",
    "niveau",
    "College",
]
# Kolommen die de app kan missen, met de waarde die dan voor elke regel geldt.
OPTIONELE_KOLOMMEN = {
    "Volgnummer": 0,
    "okt_uniek_verbintenis": 0,
    "crebo": None,
    "Cluster": None,
}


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
    naam = crebo.map(namen.astype(str).str.strip()).fillna("Onbekende opleiding")
    return df.assign(
        crebo=crebo,
        opleidingsnaam=naam,
        opleiding=naam + " (" + crebo.astype("string").fillna("geen crebo") + ")",
    )


def controleer_kolommen(data: pd.DataFrame) -> pd.DataFrame:
    """Zet kolomnamen in de vaste schrijfwijze en vul ontbrekende optionele kolommen aan.

    Hoofdletters en spaties rond een kolomnaam maken niet uit.

    Args:
        data: Bronexport zoals ingelezen.

    Returns:
        De export met de vaste kolomnamen en alle optionele kolommen.

    Raises:
        DataError: Als een verplichte kolom ontbreekt; de melding noemt de kolom.
    """
    vast = {k.lower(): k for k in [*VERPLICHTE_KOLOMMEN, *OPTIONELE_KOLOMMEN]}
    data = data.rename(columns=lambda k: vast.get(str(k).strip().lower(), k))
    ontbreekt = [k for k in VERPLICHTE_KOLOMMEN if k not in data.columns]
    if ontbreekt:
        raise DataError(
            f"In het bestand ontbreekt {'de kolom' if len(ontbreekt) == 1 else 'de kolommen'} "
            f"{', '.join(repr(k) for k in ontbreekt)}. Nodig zijn: "
            f"{', '.join(VERPLICHTE_KOLOMMEN)}. Staat alles in één kolom, sla het bestand "
            "dan op met komma, puntkomma of tab als scheidingsteken."
        )
    return data.assign(**{k: v for k, v in OPTIONELE_KOLOMMEN.items() if k not in data.columns})


def sluit_uit(
    export: pd.DataFrame, clusters: Sequence[str] = (), crebos: Sequence[int] = ()
) -> tuple[pd.DataFrame, int]:
    """Laat inschrijvingen in de gekozen clusters of met de gekozen crebo's weg.

    Args:
        export: Bronexport met vaste kolomnamen (zie ``controleer_kolommen``).
        clusters: Clusters die niet meetellen.
        crebos: Crebo's die niet meetellen.

    Returns:
        De export zonder die inschrijvingen, en het aantal studenten met minstens één
        weggelaten inschrijving.
    """
    weg = export.Cluster.isin(clusters) | pd.to_numeric(export.crebo, errors="coerce").isin(crebos)
    return export[~weg], export.loc[weg, "Deelnemernummer"].nunique()


def lees_crebotabel(pad: Path = CREBO_PAD) -> pd.DataFrame:
    """Lees de meegeleverde crebo-koppeltabel."""
    return hernoem_crebotabel(pd.read_excel(pad))


# Waarom een inschrijving niet meetelt; bij meer redenen telt de eerste.
REDENEN = {
    "student_id": "zonder deelnemernummer",
    "studiejaar": "zonder studiejaar",
    "begindatum": "zonder begindatum",
    "niveau": "zonder niveau 1 tot en met 4",
}


def _lees_velden(student_data: pd.DataFrame) -> pd.DataFrame:
    """Vaste kolomnamen, datums, studiejaar als getal en niveau als Niveau1–Niveau4.

    Entree telt als niveau 1. Wat niet te lezen is, wordt leeg.
    """
    df = controleer_kolommen(student_data).rename(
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
    for col in ["begindatum", "einddatum"]:
        df[col] = lees_datum(df[col], col)
    df["studiejaar"] = pd.to_numeric(df.studiejaar.astype(str).str[:4], errors="coerce")
    niveau = df.niveau.astype("string").str.lower().str.replace("entree", "1")
    df["niveau"] = "Niveau" + niveau.str.extract(r"([1-4])", expand=False)
    return df


def _reden_onbruikbaar(df: pd.DataFrame) -> pd.Series:
    """Per regel de reden dat die niet meetelt, of leeg als de regel bruikbaar is."""
    reden = pd.Series(pd.NA, index=df.index, dtype="string")
    for kolom, tekst in reversed(REDENEN.items()):
        reden[df[kolom].isna()] = tekst
    return reden


def onbruikbare_regels(student_data: pd.DataFrame) -> dict[str, int]:
    """Hoeveel inschrijvingen niet meetellen, per reden.

    Args:
        student_data: Bronexport, één regel per inschrijving per studiejaar.

    Returns:
        Per reden (zie ``REDENEN``) het aantal regels; alleen redenen die voorkomen.
    """
    return _reden_onbruikbaar(_lees_velden(student_data)).value_counts().to_dict()


def prepare_student_data(student_data: pd.DataFrame, crebo_data: pd.DataFrame) -> pd.DataFrame:
    """Maak van een bronexport één regel per student per studiejaar.

    Een student telt mee als een inschrijving loopt op 1 oktober. Per regel komen
    instroom, doorstroom en uitstroom erbij.

    Args:
        student_data: Bronexport, één regel per inschrijving per studiejaar.
        crebo_data: Crebo-koppeltabel, voor de opleidingsnaam.

    Returns:
        Opgeschoonde data met de kolommen instroom, doorstroom, uitstroom en jaar_in_groep.

    Raises:
        DataError: Als een verplichte kolom ontbreekt of geen inschrijving bruikbaar is.
    """
    df = koppel_opleidingsnaam(_lees_velden(student_data), hernoem_crebotabel(crebo_data))
    df = df[_reden_onbruikbaar(df).isna()].copy()
    df["studiejaar"] = df.studiejaar.astype(int)
    df["peildatum"] = pd.to_datetime(df.studiejaar.astype(str) + "-10-01")
    df = df[
        (df.begindatum <= df.peildatum) & (df.einddatum.isna() | (df.einddatum > df.peildatum))
    ].copy()
    if df.empty:
        raise DataError(
            "Geen enkele inschrijving loopt op 1 oktober van een studiejaar. Controleer of "
            "Studiejaar (bijvoorbeeld 2023-2024), begindatum en einddatum "
            "gevuld zijn en niveau een getal van 1 tot en met 4 bevat."
        )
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
    # Wie in het eerste datajaar al eerder begon, is een bestaande student. De jaren
    # vóór de data tellen mee in de jaartelling (M1, M2/M4 en M3).
    df["jaren_voor_data"] = 0
    if begindatum_betrouwbaar(df):
        eerste = df.studiejaar.min()
        voor = df.studiejaar.eq(eerste) & startjaar(df.begindatum).lt(eerste)
        df.loc[voor, ["instroom", "doorstroom"]] = [0, 1]
        df.loc[voor, "jaren_voor_data"] = eerste - startjaar(df.begindatum[voor])
    df["instroomgroep"] = df.groupby("student_id").instroom.cumsum()
    groep = df.groupby(["student_id", "instroomgroep"])
    df["jaar_in_groep"] = groep.cumcount() + 1 + groep.jaren_voor_data.transform("first")
    return df


def lees_datum(kolom: pd.Series, naam: str) -> pd.Series:
    """Lees datums als dag-maand-jaar (15-07-2021) of jaar-maand-dag (2021-07-15).

    Een lege cel blijft leeg.

    Args:
        kolom: Datums als tekst of als datum.
        naam: Kolomnaam, voor de melding.

    Raises:
        DataError: Als een gevulde cel geen datum is; de melding noemt voorbeelden.
    """
    if pd.api.types.is_datetime64_any_dtype(kolom):
        return kolom
    tekst = kolom.astype("string").str.strip()
    gevuld = tekst.notna() & tekst.ne("")
    jaar_eerst = gevuld & tekst.str.match(r"\d{4}\D")
    dag_eerst = gevuld & ~jaar_eerst
    datum = pd.Series(pd.NaT, index=kolom.index, dtype="datetime64[us]")
    datum[jaar_eerst] = pd.to_datetime(tekst[jaar_eerst], errors="coerce", format="mixed")
    datum[dag_eerst] = pd.to_datetime(
        tekst[dag_eerst], errors="coerce", format="mixed", dayfirst=True
    )
    fout = tekst[gevuld & datum.isna()]
    if not fout.empty:
        voorbeelden = ", ".join(fout.drop_duplicates().head(3))
        aantal = "1 cel" if len(fout) == 1 else f"{len(fout)} cellen"
        raise DataError(
            f"In de kolom {naam} staat in {aantal} geen datum, bijvoorbeeld: "
            f"{voorbeelden}. Gebruik dag-maand-jaar (15-07-2021) of jaar-maand-dag "
            "(2021-07-15), of laat de cel leeg."
        )
    return datum


def startjaar(begindatum: pd.Series) -> pd.Series:
    """Het studiejaar waarin een datum valt; een studiejaar begint op 1 augustus."""
    return begindatum.dt.year - begindatum.dt.month.lt(8).astype(int)


def begindatum_betrouwbaar(df: pd.DataFrame) -> bool:
    """Of de begindatum de echte start van een inschrijving is.

    Bij een betrouwbare begindatum begon het merendeel van de doorstromers in een eerder
    studiejaar. Zet een export de begindatum elk studiejaar opnieuw, dan begint bijna
    iedereen in het lopende studiejaar.

    Args:
        df: Data met studiejaar, begindatum en doorstroom.
    """
    door = df[df.doorstroom.eq(1)]
    return len(door) > 0 and startjaar(door.begindatum).lt(door.studiejaar).mean() > 0.5

"""Inlezen van een studentbestand: CSV, Excel of Numbers, herkend aan de inhoud."""

import codecs
import csv
import io
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
from numbers_parser import Document

ZIP_HANDTEKENING = b"PK\x03\x04"
SCHEIDINGSTEKENS = ",;\t"
UITLEG_FORMAAT = (
    "Gebruik een CSV-, Excel- (.xlsx) of Numbers-bestand met de kolomnamen in de eerste rij."
)


class DataError(ValueError):
    """De data is niet bruikbaar; de melding is geschreven voor de gebruiker."""


def _decodeer(ruw: bytes) -> str:
    """Zet tekst om in elke codering waarin Excel of Numbers een CSV opslaat."""
    if ruw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return ruw.decode("utf-16")
    for codering in ("utf-8-sig", "cp1252"):
        try:
            return ruw.decode(codering)
        except UnicodeDecodeError:
            pass
    return ruw.decode("latin-1")


def _lees_csv(tekst: str) -> pd.DataFrame:
    """Lees CSV-tekst met komma, puntkomma of tab als scheidingsteken."""
    begin = "\n".join(tekst.lstrip().splitlines()[:20])
    try:
        sep = csv.Sniffer().sniff(begin, delimiters=SCHEIDINGSTEKENS).delimiter
    except csv.Error:
        # Eén kolom of een te klein voorbeeld: kies het teken dat het vaakst in de kop staat.
        kop = begin.splitlines()[0] if begin else ""
        sep = max(SCHEIDINGSTEKENS, key=kop.count)
    return pd.read_csv(io.StringIO(tekst), sep=sep, low_memory=False, skip_blank_lines=True)


def _lees_numbers(ruw: bytes) -> pd.DataFrame:
    """Lees de eerste tabel van een Numbers-bestand; de eerste rij bevat de kolomnamen."""
    with tempfile.TemporaryDirectory() as map_:
        pad = Path(map_) / "data.numbers"
        pad.write_bytes(ruw)
        rijen = Document(pad).sheets[0].tables[0].rows(values_only=True)
    return pd.DataFrame(rijen[1:], columns=rijen[0])


def _zonder_lege_randen(data: pd.DataFrame) -> pd.DataFrame:
    """Haal lege rijen en kolommen weg en zet de kop goed als de tabel lager begint."""
    data = data.dropna(how="all").dropna(axis=1, how="all")
    naamloos = data.columns.astype(str).str.startswith("Unnamed:") | data.columns.isna()
    if len(data) and naamloos.all():
        # De tabel begint onder lege rijen: de eerste gevulde rij is de kop.
        data.columns = data.iloc[0].astype(str).str.strip().tolist()
        data = data.iloc[1:]
    else:
        data = data.loc[:, ~naamloos]
    data.columns = data.columns.astype(str).str.strip()
    return data.reset_index(drop=True)


def _hele_getallen_als_int(data: pd.DataFrame) -> pd.DataFrame:
    """Zet kommagetallen die alleen hele getallen bevatten om naar int, zoals een CSV geeft."""
    for kolom in data.select_dtypes("float").columns:
        waarden = data[kolom]
        if waarden.notna().all() and (waarden % 1 == 0).all():
            data[kolom] = waarden.astype("int64")
    return data


def _ontleed(ruw: bytes) -> pd.DataFrame:
    if not ruw.startswith(ZIP_HANDTEKENING):
        return _zonder_lege_randen(_lees_csv(_decodeer(ruw)))
    with zipfile.ZipFile(io.BytesIO(ruw)) as archief:
        namen = archief.namelist()
    if any(n.endswith(".iwa") for n in namen):
        data = _lees_numbers(ruw)
    else:
        data = pd.read_excel(io.BytesIO(ruw), engine="openpyxl")
    return _hele_getallen_als_int(_zonder_lege_randen(data).infer_objects())


def lees_bestand(bron: Path | bytes) -> pd.DataFrame:
    """Lees een studentbestand: CSV (elke codering en elk scheidingsteken), Excel of Numbers.

    Args:
        bron: Pad naar het bestand, of de inhoud van een geüpload bestand.

    Returns:
        De tabel uit het bestand, zonder lege rijen en kolommen eromheen.

    Raises:
        DataError: Als het bestand niet te lezen is of geen rijen bevat.
    """
    ruw = bron if isinstance(bron, bytes) else Path(bron).read_bytes()
    try:
        data = _ontleed(ruw)
    except Exception as e:
        raise DataError(f"Het bestand kan niet worden gelezen. {UITLEG_FORMAAT}") from e
    if data.empty:
        raise DataError(f"Het bestand bevat geen rijen. {UITLEG_FORMAAT}")
    return data

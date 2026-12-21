"""Elk gangbaar studentbestand is leesbaar; bij een fout volgt een Nederlandse melding."""

import pandas as pd
import pytest
from numbers_parser import Document

from markov_chain.data_preparation import prepare_student_data
from markov_chain.inlezen import DataError, lees_bestand
from markov_chain.synthetisch import DEMO_PAD

KOLOMMEN = ["student_id", "studiejaar", "niveau", "college", "instroom", "uitstroom"]


@pytest.fixture(scope="module")
def export():
    """Een stuk demodata, met een accent zodat de codering ertoe doet."""
    d = pd.read_csv(DEMO_PAD, nrows=300)
    return d.assign(College=d.College.str.replace("Zorg", "Zorg & Welzijn café"))


@pytest.fixture(scope="module")
def verwacht(export, crebo):
    return prepare_student_data(export, crebo)[KOLOMMEN]


def _schrijf_numbers(pad, data):
    doc = Document(num_header_cols=0)
    tabel = doc.sheets[0].tables[0]
    for r, rij in enumerate([list(data.columns), *data.astype(object).values.tolist()]):
        for k, waarde in enumerate(rij):
            if not pd.isna(waarde):
                tabel.write(r, k, waarde)
    doc.save(pad)


def _schrijf(pad, data, soort):
    if soort == "xlsx":
        data.to_excel(pad, index=False)
    elif soort == "xlsx-lege-randen":
        data.to_excel(pad, index=False, startrow=2, startcol=1)
    elif soort == "numbers":
        _schrijf_numbers(pad, data)
    else:
        codering, sep = soort.split("|")
        data.to_csv(pad, index=False, sep=sep, encoding=codering)


@pytest.mark.parametrize(
    "soort",
    [
        "utf-8|,",
        "utf-8-sig|;",
        "utf-16|\t",
        "cp1252|;",
        "cp1252|,",
        "xlsx",
        "xlsx-lege-randen",
        "numbers",
    ],
)
def test_elk_formaat_geeft_dezelfde_data(tmp_path, export, verwacht, crebo, soort):
    # Bewust een verkeerde extensie: het formaat wordt aan de inhoud herkend.
    pad = tmp_path / "studentdata.txt"
    _schrijf(pad, export, soort)
    gelezen = prepare_student_data(lees_bestand(pad.read_bytes()), crebo)[KOLOMMEN]
    pd.testing.assert_frame_equal(gelezen, verwacht, check_dtype=False)


def test_lege_regels_in_csv(tmp_path, export, verwacht, crebo):
    pad = tmp_path / "data.csv"
    pad.write_text("\n\n" + export.to_csv(index=False, sep=";") + "\n;;;\n")
    gelezen = prepare_student_data(lees_bestand(pad), crebo)[KOLOMMEN]
    pd.testing.assert_frame_equal(gelezen, verwacht, check_dtype=False)


def test_onleesbaar_bestand():
    with pytest.raises(DataError, match="kan niet worden gelezen"):
        lees_bestand(b"PK\x03\x04 geen echt zipbestand")


def test_leeg_bestand():
    with pytest.raises(DataError, match="geen rijen"):
        lees_bestand(b"Studiejaar;Deelnemernummer\n")


def test_ontbrekende_kolom_wordt_genoemd(export, crebo):
    with pytest.raises(DataError, match="ontbreekt de kolom 'begindatum'"):
        prepare_student_data(export.drop(columns="begindatum"), crebo)


def test_alles_in_een_kolom_geeft_uitleg(crebo):
    data = lees_bestand(b"Studiejaar|Deelnemernummer\n2020-2021|1\n")
    with pytest.raises(DataError, match="scheidingsteken"):
        prepare_student_data(data, crebo)


def test_kolomnamen_zonder_vaste_schrijfwijze(export, verwacht, crebo):
    anders = export.rename(columns={"Deelnemernummer": " deelnemernummer ", "College": "COLLEGE"})
    pd.testing.assert_frame_equal(prepare_student_data(anders, crebo)[KOLOMMEN], verwacht)


def test_optionele_kolommen_mogen_ontbreken(export, crebo):
    kaal = export.drop(
        columns=[
            "Volgnummer",
            "okt_uniek_verbintenis",
            "crebo",
            "Cluster",
            "geslaagd",
            "Leerweg",
            "Deelnemer_geslacht",
        ]
    )
    d = prepare_student_data(kaal, crebo)
    assert len(d) and (d.opleiding == "Onbekende opleiding (geen crebo)").all()


def test_geen_bruikbare_inschrijving(export, crebo):
    with pytest.raises(DataError, match="1 oktober"):
        prepare_student_data(export.assign(niveau="onbekend"), crebo)

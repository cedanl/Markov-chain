"""Opschonen van een bronexport tot een regel per student per studiejaar."""

import pandas as pd

from markov_chain.data_preparation import koppel_opleidingsnaam, prepare_student_data, sluit_uit


def _export(rijen):
    kolommen = [
        "Studiejaar",
        "Deelnemernummer",
        "Volgnummer",
        "begindatum",
        "einddatum",
        "crebo",
        "niveau",
        "College",
        "Cluster",
        "geslaagd",
        "okt_uniek_verbintenis",
    ]
    return pd.DataFrame(rijen, columns=kolommen)


def _regel(jaar, student, begin, einde="", crebo=25168, cluster="Cluster Zorg", volgnr=1):
    return [
        f"{jaar}-{jaar + 1}",
        student,
        volgnr,
        begin,
        einde,
        crebo,
        "Niveau3",
        "College Zorg",
        cluster,
        0,
        1,
    ]


def test_stromen(crebo):
    export = _export(
        [
            _regel(2020, 1, "01-08-2020"),
            _regel(2021, 1, "01-08-2020"),
            _regel(2022, 1, "01-08-2020"),
            _regel(2020, 2, "01-08-2020", "01-03-2021"),
            _regel(2022, 2, "01-08-2022", volgnr=2),
        ]
    )
    d = prepare_student_data(export, crebo).set_index(["student_id", "studiejaar"])
    assert d.loc[(1, 2020), ["instroom", "doorstroom", "uitstroom"]].tolist() == [1, 0, 0]
    assert d.loc[(1, 2021), ["instroom", "doorstroom", "uitstroom"]].tolist() == [0, 1, 0]
    # Student 2 vertrekt na 2020 en komt in 2022 terug: uitstroom en daarna opnieuw instroom.
    assert d.loc[(2, 2020), "uitstroom"] == 1
    assert d.loc[(2, 2022), ["instroom", "jaar_in_groep"]].tolist() == [1, 1]


def test_peildatum_1_oktober(crebo):
    export = _export(
        [
            _regel(2020, 1, "01-08-2020", "15-09-2020"),
            _regel(2020, 2, "15-10-2020"),
            _regel(2020, 3, "01-08-2020", "02-10-2020"),
        ]
    )
    assert prepare_student_data(export, crebo).student_id.tolist() == [3]


def _export_met_techniek():
    return _export(
        [
            _regel(2020, 1, "01-08-2020", cluster="Cluster Techniek"),
            _regel(2021, 1, "01-08-2020", cluster="Cluster Techniek"),
            _regel(2020, 2, "01-08-2020", crebo=99999),
            _regel(2020, 3, "01-08-2020"),
        ]
    )


def test_standaard_telt_alles_mee(crebo):
    d = prepare_student_data(_export_met_techniek(), crebo)
    assert sorted(d.student_id.unique()) == [1, 2, 3]


def test_sluit_uit_telt_studenten(crebo):
    export, weg = sluit_uit(_export_met_techniek(), ["Cluster Techniek"], [99999])
    assert weg == 2
    assert prepare_student_data(export, crebo).student_id.tolist() == [3]


def test_sluit_uit_crebo_als_tekst():
    export = _export_met_techniek().astype({"crebo": str})
    assert sluit_uit(export, crebos=[99999])[1] == 1


def test_een_regel_per_student_per_jaar(crebo):
    export = _export(
        [
            _regel(2020, 1, "01-08-2019", volgnr=1),
            _regel(2020, 1, "01-08-2020", volgnr=2),
        ]
    )
    d = prepare_student_data(export, crebo)
    assert len(d) == 1 and d.volgnummer.iloc[0] == 2


def test_opleidingsnaam_crebo_als_tekst_of_getal():
    tabel = pd.DataFrame({"crebo": [25168, 25169], "opleidingsnaam": ["Verzorgende IG", "Kok"]})
    export = _export([_regel(2020, 1, "01-08-2020", crebo="25168"), _regel(2020, 2, "01-08-2020")])
    d = koppel_opleidingsnaam(export, tabel)
    assert d.opleidingsnaam.tolist() == ["Verzorgende IG", "Verzorgende IG"]
    assert d.opleiding.iloc[0] == "Verzorgende IG (25168)"


def test_dubbele_crebo_in_koppeltabel_stopt_niet():
    tabel = pd.DataFrame({"crebo": [25168, 25168], "opleidingsnaam": ["Oude naam", "Nieuwe naam"]})
    d = koppel_opleidingsnaam(_export([_regel(2020, 1, "01-08-2020")]), tabel)
    assert d.opleidingsnaam.tolist() == ["Oude naam"]


def test_onbekende_of_lege_crebo():
    tabel = pd.DataFrame({"crebo": [25169], "opleidingsnaam": ["Kok"]})
    export = _export([_regel(2020, 1, "01-08-2020"), _regel(2020, 2, "01-08-2020", crebo="")])
    d = koppel_opleidingsnaam(export, tabel)
    assert d.opleiding.tolist() == [
        "Onbekende opleiding (25168)",
        "Onbekende opleiding (geen crebo)",
    ]


def test_regels_zonder_crebo_blijven_in_de_data(crebo):
    export = _export([_regel(2020, 1, "01-08-2020", crebo="")])
    assert len(prepare_student_data(export, crebo)) == 1

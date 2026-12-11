"""Opschonen van een bronexport tot een regel per student per studiejaar."""

import pandas as pd

from markov_chain.data_preparation import prepare_student_data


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


def test_filter_techniek_en_crebo_99999(crebo):
    export = _export(
        [
            _regel(2020, 1, "01-08-2020", cluster="Cluster Techniek"),
            _regel(2020, 2, "01-08-2020", crebo=99999),
            _regel(2020, 3, "01-08-2020"),
        ]
    )
    assert prepare_student_data(export, crebo).student_id.tolist() == [3]


def test_een_regel_per_student_per_jaar(crebo):
    export = _export(
        [
            _regel(2020, 1, "01-08-2019", volgnr=1),
            _regel(2020, 1, "01-08-2020", volgnr=2),
        ]
    )
    d = prepare_student_data(export, crebo)
    assert len(d) == 1 and d.volgnummer.iloc[0] == 2

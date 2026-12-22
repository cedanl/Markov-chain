"""Opschonen van een bronexport tot een regel per student per studiejaar."""

import pandas as pd
import pytest

from markov_chain.data_preparation import (
    begindatum_betrouwbaar,
    koppel_opleidingsnaam,
    lees_datum,
    onbruikbare_regels,
    prepare_student_data,
    sluit_uit,
)
from markov_chain.hierarchisch_model import prepare_hierarchy, stromen_per_opleiding
from markov_chain.inlezen import DataError
from markov_chain.markov_preparation import prepare_markov_data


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


@pytest.mark.parametrize(
    "tekst", ["05-11-2020", "05/11/2020", "5-11-2020", "2020-11-05", "2020/11/05"]
)
def test_datum_dag_eerst_of_jaar_eerst(tekst):
    # Dag 5 kan ook een maand zijn: zo valt een verwisseling op.
    assert lees_datum(pd.Series([tekst]), "einddatum")[0] == pd.Timestamp("2020-11-05")


def test_einddatum_jaar_eerst_op_peildatum(crebo):
    export = _export(
        [
            _regel(2020, 1, "2020-08-01", "2020-10-02"),
            _regel(2020, 2, "2020-08-01", "2020-09-15"),
        ]
    )
    assert prepare_student_data(export, crebo).student_id.tolist() == [1]


def test_lege_einddatum_blijft_leeg():
    assert lees_datum(pd.Series(["", None, " "]), "einddatum").isna().all()


def test_onleesbare_datum_geeft_melding(crebo):
    export = _export([_regel(2020, 1, "01-08-2020", "onbekend"), _regel(2020, 2, "01-08-2020")])
    with pytest.raises(DataError, match="einddatum.*onbekend"):
        prepare_student_data(export, crebo)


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


def _anna_en_bram():
    """Anna begon in 2017, vóór de data (2019–2021); Bram begint in 2019."""
    rijen = [_regel(j, 1, "01-08-2017") for j in (2019, 2020, 2021)]
    rijen += [_regel(j, 2, "01-08-2019") for j in (2019, 2020)]
    # Doorstromers met een begindatum in een eerder jaar maken de begindatum betrouwbaar.
    rijen += [_regel(j, 10 + k, "01-08-2018") for k in range(3) for j in (2019, 2020)]
    return _export(rijen)


def test_eerder_begonnen_student_is_geen_instroom(crebo):
    d = prepare_student_data(_anna_en_bram(), crebo).set_index(["student_id", "studiejaar"])
    assert d.loc[(1, 2019), ["instroom", "doorstroom"]].tolist() == [0, 1]
    assert d.loc[(2, 2019), ["instroom", "doorstroom"]].tolist() == [1, 0]
    assert d.loc[1].jaar_in_groep.tolist() == [3, 4, 5]
    assert d.loc[2].jaar_in_groep.tolist() == [1, 2]


def test_jaartelling_per_indeling_gaat_uit_van_begindatum(crebo):
    d = prepare_hierarchy(prepare_markov_data(prepare_student_data(_anna_en_bram(), crebo)))
    anna = d[d.student_id.eq(1)]
    assert anna.jaar_in_traject.tolist() == [3, 4, 5]
    assert anna.status.tolist() == ["jaar_3", "jaar_>3", "jaar_>3"]
    assert anna.collegejaar.tolist() == ["3", "4", "5"]
    assert anna.instellingsjaar.tolist() == ["3", "4", "5"]
    assert not anna.markov_status.str.endswith("_nieuw").any()


def test_begindatum_per_jaar_opnieuw_gezet(crebo):
    rijen = [_regel(j, s, f"01-08-{j}") for s in (1, 2, 3) for j in (2019, 2020, 2021)]
    export = _export(rijen)
    d = prepare_student_data(export, crebo)
    assert not begindatum_betrouwbaar(d)
    assert d[d.studiejaar.eq(2019)].instroom.eq(1).all()


def test_opleidingswissel_bij_m5(crebo):
    """Een wissel is uitstroom bij de oude en instroom bij de nieuwe opleiding."""
    rijen = [
        _regel(2019, 1, "01-08-2019", crebo=25168),
        _regel(2020, 1, "01-08-2019", crebo=25168),
        _regel(2021, 1, "01-08-2021", crebo=25169, volgnr=2),
        _regel(2022, 1, "01-08-2021", crebo=25169, volgnr=2),
    ]
    d = prepare_hierarchy(prepare_markov_data(prepare_student_data(_export(rijen), crebo)))
    assert d.instroom.tolist() == [1, 0, 0, 0]
    assert d.opleidingsjaar.tolist() == ["1", "2", "1", "2"]
    m5 = stromen_per_opleiding(d)
    assert m5.instroom.tolist() == [1, 0, 1, 0]
    assert m5.uitstroom.tolist() == [0, 1, 0, 0]


@pytest.mark.parametrize("niveau", ["Entree", "entree", "Niveau 1 Entree", "1"])
def test_entree_is_niveau_1(crebo, niveau):
    export = _export([_regel(2020, 1, "01-08-2020")])
    export["niveau"] = niveau
    assert prepare_student_data(export, crebo).niveau.tolist() == ["Niveau1"]


def test_onbruikbare_regels_per_reden(crebo):
    export = _export(
        [
            _regel(2020, 1, "01-08-2020"),
            _regel(2020, 2, ""),
            _regel(2020, 3, "01-08-2020"),
            _regel(2020, 4, "01-08-2020"),
        ]
    )
    export.loc[2, "niveau"] = "5"
    export.loc[3, "Studiejaar"] = ""
    assert onbruikbare_regels(export) == {
        "zonder begindatum": 1,
        "zonder niveau 1 tot en met 4": 1,
        "zonder studiejaar": 1,
    }
    assert prepare_student_data(export, crebo).student_id.tolist() == [1]

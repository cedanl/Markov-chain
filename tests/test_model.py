"""Rekenregels van het Markov-model op de demodata."""

import numpy as np
import pandas as pd
import pytest

from markov_chain.analyse import (
    MODELS,
    bereid_voor,
    filteropties,
    forecast_table,
    foutmarge_per_opleiding,
    history,
    history_per_groep,
    indelingsgroep,
    lees_export,
    niet_meegeteld,
    sprongen,
)
from markov_chain.hierarchisch_model import (
    VARIANTEN,
    compare_actual,
    fit_predict,
    stromen_per_opleiding,
)
from markov_chain.synthetisch import DEMO_PAD

TRAIN = list(range(2016, 2022))
TEST = [2022, 2023]


@pytest.mark.parametrize("variant", VARIANTEN)
@pytest.mark.parametrize("methode", MODELS)
def test_overgangskansen_tellen_op_tot_1(demo, variant, methode):
    _, _, matrices, _ = fit_predict(demo, variant, TRAIN, TEST, methode, True)
    for p in matrices.values():
        # Bij M5 per doeljaar een matrix per opleiding.
        for m in p.values() if isinstance(p, dict) else [p]:
            assert np.allclose(m.sum(axis=1), 1)
            assert (m.to_numpy() >= 0).all()


def test_studentenbalans(demo):
    """Beginpopulatie − uitstroom + instroom = populatie in het doeljaar."""
    f, e, _, _ = fit_predict(demo, "M1", TRAIN, TEST[:1], "stationair", True)
    begin = demo.studiejaar.eq(TRAIN[-1]).sum()
    instroom = demo[demo.studiejaar.eq(TEST[0])].instroom.sum()
    assert f.Totaal.sum() == pytest.approx(begin - e.Uitstroom.sum() + instroom)


def test_testjaar_niet_in_training(demo):
    """Uitkomst verandert niet als de overgangen na het laatste trainjaar anders zijn."""
    voor = fit_predict(demo, "M2", TRAIN, TEST[:1], "stationair", True)[2][TEST[0]]
    anders = demo.copy()
    anders.loc[anders.studiejaar.eq(TRAIN[-1]), "uitstroom"] = 1
    na = fit_predict(anders, "M2", TRAIN, TEST[:1], "stationair", True)[2][TEST[0]]
    assert np.allclose(voor.to_numpy(), na.to_numpy())


def test_werkelijke_uitstroom_uit_jaar_ervoor(demo):
    f, e, _, _ = fit_predict(demo, "M1", TRAIN, TEST, "stationair", True)
    r = compare_actual(demo, f, e, TEST, [])
    uit = r[r.Onderdeel.eq("Uitstroom")].set_index("Studiejaar").Werkelijk
    for jaar in TEST:
        assert uit[jaar] == demo[demo.studiejaar.eq(jaar - 1)].uitstroom.sum()


def test_te_weinig_trainjaren(demo):
    with pytest.raises(ValueError):
        fit_predict(demo, "M1", [2020, 2021], [2022])


def test_filteropties_en_weglaten_demodata():
    export = lees_export(DEMO_PAD)
    clusters, opleidingen = filteropties(export)
    assert "Cluster Techniek" in clusters
    assert all(f"({c})" in naam for c, naam in opleidingen.items())
    alles, geen = bereid_voor(export)
    zonder, weg = bereid_voor(export, ["Cluster Techniek"])
    assert geen == 0 and weg > 0
    assert "College Techniek" in set(alles.college) - set(zonder.college)


def test_onbetrouwbare_begindatum_laat_eerste_jaar_weg():
    export = lees_export(DEMO_PAD)
    export = export.assign(begindatum="01-08-" + export.Studiejaar.str[:4])
    df, _ = bereid_voor(export)
    assert df.studiejaar.min() == 2016


@pytest.mark.parametrize("variant", list(VARIANTEN))
def test_groepen_tellen_op_tot_instelling(demo, variant):
    years = sorted(demo.studiejaar.unique())
    group = indelingsgroep(variant)
    per_groep = history_per_groep(demo, years, group).groupby("Studiejaar").sum(numeric_only=True)
    totaal = history(demo, years).set_index("Studiejaar")
    for k in ["Totaal", "Instroom", "Doorstroom"]:
        assert per_groep[k].tolist() == totaal[k].tolist()
    f, e, _, _ = fit_predict(demo, variant, years, [years[-1] + 1], "laatste_jaar")
    assert forecast_table(f, e, group).Totaal.sum() == pytest.approx(
        forecast_table(f, e).Totaal.sum()
    )


def test_indelingsgroep():
    assert [indelingsgroep(v) for v in VARIANTEN] == [
        [],
        ["niveau"],
        ["college"],
        ["college", "niveau"],
        ["opleiding"],
    ]


def test_m5_studentenbalans_per_opleiding(demo):
    """Per opleiding: begin − uitstroom (incl. wissel) + instroom (incl. wissel) = doeljaar."""
    d = stromen_per_opleiding(demo)
    f, e, _, _ = fit_predict(demo, "M5", TRAIN, TEST[:1], "stationair", True)
    begin = d[d.studiejaar.eq(TRAIN[-1])].groupby("opleiding").size()
    instroom = d[d.studiejaar.eq(TEST[0])].groupby("opleiding").instroom.sum()
    verwacht = begin.sub(e.groupby("opleiding").Uitstroom.sum(), fill_value=0).add(
        instroom, fill_value=0
    )
    voorspeld = f.groupby("opleiding").Totaal.sum()
    assert np.allclose(voorspeld.reindex(verwacht.index, fill_value=0), verwacht)


def test_foutmarge_per_opleiding(demo):
    m = foutmarge_per_opleiding(demo, 2015, [2023, 2024], "stationair")
    assert set(m.opleiding) == set(demo[demo.studiejaar.isin([2023, 2024])].opleiding)
    assert (m["Foutmarge (studenten)"] >= 0).all() and (m["Foutmarge (%)"] >= 0).all()


def test_sprongen_boven_20_procent():
    h = pd.DataFrame({"Studiejaar": [2023, 2024], "Totaal": [100, 100], "Instroom": [0, 0]})
    p = pd.DataFrame({"Studiejaar": [2025, 2026], "Totaal": [119, 150], "Instroom": [5, 5]})
    s = sprongen(h, p, ["Totaal", "Instroom"])
    # 100 → 119 blijft onder de grens, 119 → 150 niet; vanaf 0 is geen percentage te geven.
    assert s[["Studiejaar", "Stroom"]].values.tolist() == [[2026, "Totaal"]]
    assert s["Verandering (%)"].round(1).tolist() == [26.1]


def test_niet_meegeteld():
    export = pd.DataFrame(
        {
            "Studiejaar": ["2020-2021"] * 3,
            "Deelnemernummer": [1, 2, 3],
            "begindatum": ["01-08-2020", "", ""],
            "einddatum": [""] * 3,
            "niveau": ["Niveau3", "Niveau3", "Niveau9"],
            "College": ["A"] * 3,
        }
    )
    assert niet_meegeteld(export) == ("2 inschrijvingen tellen niet mee: 2 zonder begindatum.")
    assert niet_meegeteld(export.iloc[:1]) == ""


@pytest.mark.parametrize("variant", ["M1", "M2", "M3", "M4"])
def test_geen_behoudstatus_voor_lege_statussen(demo, variant):
    assert fit_predict(demo, variant, TRAIN, TEST, "stationair", True)[3] == []

"""De synthetische data is reproduceerbaar en heeft een samenhangend studieverloop."""

import pandas as pd
import pytest

from markov_chain.synthetisch import (
    DATUMNOTATIE,
    DEMO_PAD,
    EERSTE_JAAR,
    LAATSTE_JAAR,
    genereer,
)


@pytest.fixture(scope="module")
def ruw():
    return genereer()


def test_demobestand_is_actueel(ruw):
    opgeslagen = pd.read_csv(DEMO_PAD, keep_default_na=False)
    pd.testing.assert_frame_equal(ruw, opgeslagen, check_dtype=False)


def test_studiejaren(ruw):
    jaren = ruw.Studiejaar.str[:4].astype(int)
    assert jaren.min() == EERSTE_JAAR and jaren.max() == LAATSTE_JAAR


def test_een_einddatum_per_inschrijving(ruw):
    per_inschrijving = ruw.groupby(["Deelnemernummer", "Volgnummer"])
    assert per_inschrijving.einddatum.nunique(dropna=False).eq(1).all()
    assert per_inschrijving.crebo.nunique().eq(1).all()


def test_eerste_jaar_bevat_ouderejaars(ruw):
    eerste = ruw[ruw.Studiejaar.str[:4].astype(int).eq(EERSTE_JAAR)]
    begin = pd.to_datetime(eerste.begindatum, format=DATUMNOTATIE)
    assert (begin < f"{EERSTE_JAAR}-08-01").mean() > 0.4


def test_stromen_sluiten_aan(demo):
    assert (demo.instroom + demo.doorstroom).eq(1).all()
    laatste = demo.studiejaar.max()
    assert demo.loc[demo.studiejaar.eq(laatste), "uitstroom"].eq(0).all()


def test_uitval_zonder_diploma_hoger_in_eerste_jaar(demo):
    d = demo[demo.studiejaar.between(demo.studiejaar.min() + 1, demo.studiejaar.max() - 1)]
    uitval = d.uitstroom.eq(1) & d.geslaagd.eq(0)
    assert uitval[d.jaar_in_groep.eq(1)].mean() > uitval[d.jaar_in_groep.eq(2)].mean()


def test_opstroom_zonder_afstroom(demo):
    assert demo.opstroom.sum() > 0
    assert demo.afstroom.sum() == 0


def test_geen_instroompiek_in_eerste_datajaar(demo):
    instroom = demo.groupby("studiejaar").instroom.sum()
    assert instroom.iloc[0] < 1.3 * instroom.iloc[1:].median()

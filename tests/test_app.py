"""Het startscherm en elke pagina draaien zonder fouten op de demodata."""

import pytest
from streamlit.testing.v1 import AppTest

from markov_chain.cli import APP_FILE

PAGINAS = sorted(p.stem for p in (APP_FILE.parent / "paginas").glob("*.py") if p.stem != "start")


def _met_demodata() -> AppTest:
    at = AppTest.from_file(str(APP_FILE), default_timeout=120)
    at.run()
    at.button(key="demo").click().run()
    return at


def test_start_zonder_data_toont_alleen_keuze():
    at = AppTest.from_file(str(APP_FILE), default_timeout=120)
    at.run()
    assert not at.exception
    assert [b.key for b in at.button] == ["demo"]
    assert len(at.get("file_uploader")) == 1


@pytest.mark.parametrize("pagina", PAGINAS)
def test_pagina(pagina):
    at = _met_demodata()
    at.switch_page(str(APP_FILE.parent / "paginas" / f"{pagina}.py"))
    at.run()
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]
    assert at.title[0].value != "Studentenprognose MBO" or pagina == "overzicht"

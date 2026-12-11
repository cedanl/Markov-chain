"""Elke pagina van de app draait zonder fouten op de demodata."""

import pytest
from streamlit.testing.v1 import AppTest

from markov_chain.cli import APP_FILE

PAGINAS = sorted(p.stem for p in (APP_FILE.parent / "paginas").glob("*.py"))


@pytest.mark.parametrize("pagina", PAGINAS)
def test_pagina(pagina):
    at = AppTest.from_file(str(APP_FILE), default_timeout=120)
    at.run()
    if pagina != "overzicht":
        at.switch_page(str(APP_FILE.parent / "paginas" / f"{pagina}.py"))
        at.run()
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]

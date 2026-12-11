import pytest

from markov_chain.analyse import laad_studentdata
from markov_chain.data_preparation import lees_crebotabel
from markov_chain.synthetisch import DEMO_PAD


@pytest.fixture(scope="session")
def crebo():
    return lees_crebotabel()


@pytest.fixture(scope="session")
def demo():
    """Demodata zoals de app die inleest."""
    return laad_studentdata(DEMO_PAD)

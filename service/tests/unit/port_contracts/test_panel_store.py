import pytest

from port_contracts.panel_store import *  # noqa: F401,F403
from fakes import InMemoryPanelStore


@pytest.fixture
def store():
    return InMemoryPanelStore()

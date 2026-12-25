import pytest

from port_contracts.research_store import *  # noqa: F401,F403
from fakes import InMemoryResearchStore


@pytest.fixture
def research_store():
    return InMemoryResearchStore()

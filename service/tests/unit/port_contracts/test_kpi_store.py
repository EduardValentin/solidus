import pytest

from port_contracts.kpi_store import *  # noqa: F401,F403
from fakes.kpi_store import InMemoryKpiStore


@pytest.fixture
def kpi_store():
    return InMemoryKpiStore()

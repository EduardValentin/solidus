import pytest

from port_contracts.projection_store import *  # noqa: F401,F403
from fakes import InMemoryProjectionStore


@pytest.fixture
def store():
    return InMemoryProjectionStore()

import pytest

from port_contracts.company_store import *  # noqa: F401,F403
from fakes import InMemoryStorage


@pytest.fixture
def storage():
    return InMemoryStorage()


@pytest.fixture
def store(storage):
    opened = storage.open()
    yield opened
    opened.close()

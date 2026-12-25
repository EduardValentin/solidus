from itertools import count

import pytest

from port_contracts.run_store import *  # noqa: F401,F403
from fakes import InMemoryRunStore


@pytest.fixture
def run_store():
    return InMemoryRunStore()


@pytest.fixture
def queue_job():
    ids = count(1)
    return lambda company: next(ids)

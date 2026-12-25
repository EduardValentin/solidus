from itertools import count

import pytest

from port_contracts.thread_store import *  # noqa: F401,F403
from fakes import InMemoryThreadStore


@pytest.fixture
def thread_store():
    return InMemoryThreadStore()


@pytest.fixture
def run_id():
    ids = count(1)
    return lambda company: next(ids)

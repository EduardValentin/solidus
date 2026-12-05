import pytest

from port_contracts.job_queue import *  # noqa: F401,F403
from fakes import InMemoryJobQueue


@pytest.fixture
def queue():
    return InMemoryJobQueue()

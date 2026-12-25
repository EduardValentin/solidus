import pytest

from port_contracts.agent_runner import *  # noqa: F401,F403
from fakes import FakeAgentRunner


@pytest.fixture
def scripted():
    return FakeAgentRunner

import pytest
import responses

from solidus.sources.sec.fetch.cache import RawCache
from solidus.sources.sec.fetch.http import SecHttp
from solidus.sources.sec.fetch.source import HttpSecSource


@pytest.fixture(autouse=True)
def mocked_network():
    responses.start()
    yield
    responses.stop()
    responses.reset()


@pytest.fixture
def cache(tmp_path):
    return RawCache(tmp_path / "raw")


@pytest.fixture
def sleeps():
    return []


@pytest.fixture
def http(cache, sleeps):
    return SecHttp("Test Agent test@example.com", cache, sleep=sleeps.append)


@pytest.fixture
def source(http):
    return HttpSecSource(http)

import pytest

from solidus.sources.sec.fetch.cache import RawCache
from solidus.sources.sec.fetch.http import SecHttp
from solidus.sources.sec.fetch.source import HttpSecSource


@pytest.fixture(autouse=True)
def network_mocked(mocked_network):
    pass


@pytest.fixture
def cache(tmp_path):
    return RawCache(tmp_path / "raw")


@pytest.fixture
def http(cache, sleeps):
    return SecHttp("Test Agent test@example.com", cache, sleep=sleeps.append)


@pytest.fixture
def source(http):
    return HttpSecSource(http)

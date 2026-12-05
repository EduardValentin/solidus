import pytest

from solidus.app.config import ConfigError
from solidus.app.runtime import open_store


def test_opening_the_store_without_a_database_address_is_refused(monkeypatch):
    monkeypatch.delenv("RESEARCH_DATABASE_URL", raising=False)
    with pytest.raises(ConfigError, match="RESEARCH_DATABASE_URL"):
        with open_store():
            pass

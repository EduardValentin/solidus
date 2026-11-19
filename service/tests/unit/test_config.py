import pytest

from research_data import config


def test_database_path_is_per_subject(monkeypatch, tmp_path):
    monkeypatch.setenv("RESEARCH_WORKSPACE", str(tmp_path))
    assert config.database_path("NKE") == tmp_path / "tickers" / "NKE" / "NKE.sqlite"
    assert config.sec_cache_dir() == tmp_path / ".raw" / "sec"
    assert config.documents_dir("NKE") == tmp_path / "tickers" / "NKE" / ".raw" / "documents"


def test_placeholder_user_agent_is_rejected(monkeypatch):
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Your Name you@example.com")
    with pytest.raises(config.ConfigError):
        config.sec_user_agent()


def test_unset_user_agent_is_rejected(monkeypatch):
    monkeypatch.delenv("SR_SEC_USER_AGENT", raising=False)
    with pytest.raises(config.ConfigError):
        config.sec_user_agent()


def test_years_of_history_defaults_to_ten(monkeypatch):
    monkeypatch.delenv("SR_YEARS_OF_HISTORY", raising=False)
    assert config.years_of_history() == 10

from pathlib import Path

import pytest

from solidus.app import config


def test_the_documents_and_the_sec_cache_default_to_the_raw_folder_of_the_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("RESEARCH_DOCUMENTS_DIR", raising=False)
    monkeypatch.delenv("RESEARCH_SEC_CACHE_DIR", raising=False)
    assert config.documents_dir() == Path.cwd() / ".raw" / "documents"
    assert config.sec_cache_dir() == Path.cwd() / ".raw" / "sec"


def test_the_documents_and_the_sec_cache_are_read_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("RESEARCH_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("RESEARCH_SEC_CACHE_DIR", str(tmp_path / "sec"))
    assert config.documents_dir() == tmp_path / "documents"
    assert config.sec_cache_dir() == tmp_path / "sec"


def test_placeholder_user_agent_is_rejected(monkeypatch):
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Your Name you@example.com")
    with pytest.raises(config.ConfigError):
        config.sec_user_agent()


def test_unset_user_agent_is_rejected(monkeypatch):
    monkeypatch.delenv("SR_SEC_USER_AGENT", raising=False)
    with pytest.raises(config.ConfigError):
        config.sec_user_agent()


@pytest.mark.parametrize("years", ["0", "-3"])
def test_years_of_history_below_one_is_refused(monkeypatch, years):
    monkeypatch.setenv("SR_YEARS_OF_HISTORY", years)
    with pytest.raises(config.ConfigError, match="SR_YEARS_OF_HISTORY"):
        config.years_of_history()


def test_years_of_history_defaults_to_ten(monkeypatch):
    monkeypatch.delenv("SR_YEARS_OF_HISTORY", raising=False)
    assert config.years_of_history() == 10


def test_the_api_binds_to_localhost_by_default(monkeypatch):
    monkeypatch.delenv("RESEARCH_API_HOST", raising=False)
    assert config.api_host() == "127.0.0.1"


def test_research_api_host_overrides_the_api_address(monkeypatch):
    monkeypatch.setenv("RESEARCH_API_HOST", "0.0.0.0")
    assert config.api_host() == "0.0.0.0"


def test_an_unset_database_address_is_refused(monkeypatch):
    monkeypatch.delenv("RESEARCH_DATABASE_URL", raising=False)
    with pytest.raises(config.ConfigError, match="RESEARCH_DATABASE_URL"):
        config.database_url()


def test_the_database_address_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://a@b/c")
    assert config.database_url() == "postgresql://a@b/c"


def test_the_base_path_is_empty_by_default(monkeypatch):
    monkeypatch.delenv("APP_BASE_PATH", raising=False)
    assert config.base_path() == ""


def test_the_base_path_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("APP_BASE_PATH", "/investing-research")
    assert config.base_path() == "/investing-research"


def test_a_base_path_without_a_leading_slash_is_refused(monkeypatch):
    monkeypatch.setenv("APP_BASE_PATH", "investing-research")
    with pytest.raises(config.ConfigError, match="APP_BASE_PATH"):
        config.base_path()


@pytest.mark.parametrize("path", ["/investing-research/", "/"])
def test_a_base_path_ending_in_a_slash_is_refused(monkeypatch, path):
    monkeypatch.setenv("APP_BASE_PATH", path)
    with pytest.raises(config.ConfigError, match="APP_BASE_PATH"):
        config.base_path()


@pytest.mark.parametrize("configured, added", [(None, ()), ("", ()), (" , ", ()), ("Test.Example, api ,", ("test.example", "api"))])
def test_the_local_hosts_are_always_allowed(monkeypatch, configured, added):
    if configured is None:
        monkeypatch.delenv("RESEARCH_ALLOWED_HOSTS", raising=False)
    else:
        monkeypatch.setenv("RESEARCH_ALLOWED_HOSTS", configured)
    assert config.allowed_hosts() == ("localhost", "127.0.0.1", *added)


SECRET = "sk-not-a-real-key"
BILLED_KEY = (
    "RESEARCH_AGENT_AUTH is subscription and ANTHROPIC_API_KEY is set; the key would be billed in place of the "
    "subscription, so unset ANTHROPIC_API_KEY or set RESEARCH_AGENT_AUTH to api_key"
)


@pytest.mark.parametrize("auth", [None, "", "subscription"])
def test_a_key_beside_the_subscription_is_refused(monkeypatch, auth):
    if auth is None:
        monkeypatch.delenv("RESEARCH_AGENT_AUTH", raising=False)
    else:
        monkeypatch.setenv("RESEARCH_AGENT_AUTH", auth)
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    with pytest.raises(config.ConfigError) as refused:
        config.refuse_a_billed_key()
    assert str(refused.value) == BILLED_KEY


def test_a_key_with_api_key_auth_is_accepted(monkeypatch):
    monkeypatch.setenv("RESEARCH_AGENT_AUTH", "api_key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    config.refuse_a_billed_key()
    assert config.agent_auth() == "api_key"


def test_a_subscription_without_a_key_is_accepted(monkeypatch):
    monkeypatch.delenv("RESEARCH_AGENT_AUTH", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    config.refuse_a_billed_key()
    assert config.agent_auth() == "subscription"


def test_an_unknown_agent_auth_is_refused(monkeypatch):
    monkeypatch.setenv("RESEARCH_AGENT_AUTH", "oauth")
    with pytest.raises(config.ConfigError) as refused:
        config.refuse_a_billed_key()
    assert str(refused.value) == "RESEARCH_AGENT_AUTH must be subscription or api_key"


@pytest.mark.parametrize("auth, credential", [
    ("subscription", "CLAUDE_CODE_OAUTH_TOKEN"), ("api_key", "ANTHROPIC_API_KEY"),
])
def test_the_credential_its_setting_needs_is_enough(monkeypatch, auth, credential):
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("RESEARCH_AGENT_AUTH", auth)
    monkeypatch.setenv(credential, SECRET)
    config.refuse_a_missing_credential()


AGENT_SETTINGS = [
    ("RESEARCH_AGENT_RUNTIME", config.agent_runtime, "claude_sdk", "claude_sdk"),
    ("RESEARCH_RUN_BUDGET_USD", config.run_budget_usd, 50.0, "12.5"),
    ("RESEARCH_RUN_ID_HEADER", config.run_id_header, "X-Research-Run", "X-Other"),
    ("RESEARCH_TOOLS_URL", config.tools_url, "http://127.0.0.1:8321/mcp", "http://api:8321/mcp"),
]


@pytest.mark.parametrize("name, read, default, value", AGENT_SETTINGS)
def test_an_agent_setting_has_a_default_and_is_read_from_the_environment(monkeypatch, name, read, default, value):
    monkeypatch.setenv(name, "")
    assert read() == default
    monkeypatch.setenv(name, value)
    assert read() == type(default)(value)


@pytest.mark.parametrize("budget", ["0", "-1", "plenty", "nan", "inf"])
def test_a_budget_limit_that_is_no_amount_is_refused(monkeypatch, budget):
    monkeypatch.setenv("RESEARCH_RUN_BUDGET_USD", budget)
    with pytest.raises(config.ConfigError, match="RESEARCH_RUN_BUDGET_USD must be a number of dollars above 0"):
        config.run_budget_usd()


def test_steps_run_three_at_once_unless_a_setting_says_otherwise(monkeypatch):
    monkeypatch.delenv("RESEARCH_PARALLEL_STEPS", raising=False)
    assert config.parallel_steps() == 3
    monkeypatch.setenv("RESEARCH_PARALLEL_STEPS", "")
    assert config.parallel_steps() == 3
    monkeypatch.setenv("RESEARCH_PARALLEL_STEPS", "1")
    assert config.parallel_steps() == 1


@pytest.mark.parametrize("steps", ["0", "-1", "1.5", "several"])
def test_a_number_of_parallel_steps_that_is_no_count_is_refused(monkeypatch, steps):
    monkeypatch.setenv("RESEARCH_PARALLEL_STEPS", steps)
    with pytest.raises(config.ConfigError, match="RESEARCH_PARALLEL_STEPS must be a whole number of at least 1"):
        config.parallel_steps()


def test_each_tier_has_a_model_that_a_setting_replaces(monkeypatch):
    for tier in ("SMALL", "MEDIUM", "LARGE"):
        monkeypatch.delenv(f"RESEARCH_AGENT_MODEL_{tier}", raising=False)
    assert config.agent_models() == {
        "small": "claude-haiku-5-5", "medium": "claude-sonnet-5-6", "large": "claude-opus-5-6"}
    monkeypatch.setenv("RESEARCH_AGENT_MODEL_SMALL", "other-model")
    assert config.agent_models()["small"] == "other-model"


def test_the_agent_folders_have_defaults_and_are_read_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("RESEARCH_AGENTS_DIR", raising=False)
    monkeypatch.delenv("RESEARCH_AGENT_STATE_DIR", raising=False)
    assert config.agents_dir() == Path.cwd() / "service" / "agents"
    assert config.agent_state_dir() == Path.cwd() / ".raw" / "agent-state"
    monkeypatch.setenv("RESEARCH_AGENTS_DIR", "/app/agents")
    monkeypatch.setenv("RESEARCH_AGENT_STATE_DIR", "/data/agent-state")
    assert (config.agents_dir(), config.agent_state_dir()) == (Path("/app/agents"), Path("/data/agent-state"))


def test_no_frontend_is_served_by_default(monkeypatch):
    monkeypatch.delenv("RESEARCH_FRONTEND_DIR", raising=False)
    assert config.frontend_dir() is None


def test_the_frontend_folder_is_read_from_the_environment(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text("<!doctype html>")
    monkeypatch.setenv("RESEARCH_FRONTEND_DIR", str(tmp_path))
    assert config.frontend_dir() == tmp_path


def test_a_frontend_folder_without_an_index_page_is_refused(monkeypatch, tmp_path):
    monkeypatch.setenv("RESEARCH_FRONTEND_DIR", str(tmp_path))
    with pytest.raises(config.ConfigError, match="make web-build or unset RESEARCH_FRONTEND_DIR"):
        config.frontend_dir()

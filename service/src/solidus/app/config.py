import os
from pathlib import Path

PLACEHOLDER_USER_AGENT = "Your Name you@example.com"
AGENT_AUTHS = ("subscription", "api_key")
AGENT_RUNTIMES = ("claude_sdk",)
AGENT_MODELS = {"small": "claude-haiku-5-5", "medium": "claude-sonnet-5-6", "large": "claude-opus-5-6"}
PARALLEL_STEPS = 3


class ConfigError(Exception):
    pass


def sec_user_agent() -> str:
    value = os.environ.get("SR_SEC_USER_AGENT", "").strip()
    if not value or value == PLACEHOLDER_USER_AGENT:
        raise ConfigError("SR_SEC_USER_AGENT must be set to a real name and email")
    return value


def years_of_history() -> int:
    years = int(os.environ.get("SR_YEARS_OF_HISTORY") or 10)
    if years < 1:
        raise ConfigError("SR_YEARS_OF_HISTORY must be at least 1")
    return years


def api_host() -> str:
    return os.environ.get("RESEARCH_API_HOST") or "127.0.0.1"


def base_path() -> str:
    value = os.environ.get("APP_BASE_PATH", "").strip()
    if value and (not value.startswith("/") or value.endswith("/")):
        raise ConfigError("APP_BASE_PATH must be empty or start with a slash and not end with one, such as /investing-research")
    return value


def frontend_dir() -> Path | None:
    value = os.environ.get("RESEARCH_FRONTEND_DIR", "").strip()
    if not value:
        return None
    directory = Path(value)
    if not (directory / "index.html").is_file():
        raise ConfigError(f"RESEARCH_FRONTEND_DIR holds no index.html at {directory}; "
                          "build it with make web-build or unset RESEARCH_FRONTEND_DIR")
    return directory


def allowed_hosts() -> tuple[str, ...]:
    configured = os.environ.get("RESEARCH_ALLOWED_HOSTS", "").split(",")
    return "localhost", "127.0.0.1", *(host.strip().lower() for host in configured if host.strip())


def agent_auth() -> str:
    value = os.environ.get("RESEARCH_AGENT_AUTH", "").strip() or "subscription"
    if value not in AGENT_AUTHS:
        raise ConfigError("RESEARCH_AGENT_AUTH must be subscription or api_key")
    return value


def refuse_a_billed_key() -> None:
    if agent_auth() == "subscription" and os.environ.get("ANTHROPIC_API_KEY"):
        raise ConfigError(
            "RESEARCH_AGENT_AUTH is subscription and ANTHROPIC_API_KEY is set; the key would be billed in place "
            "of the subscription, so unset ANTHROPIC_API_KEY or set RESEARCH_AGENT_AUTH to api_key"
        )


def refuse_a_missing_credential() -> None:
    if agent_auth() == "subscription":
        if not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN", "").strip():
            raise ConfigError("RESEARCH_AGENT_AUTH is subscription but CLAUDE_CODE_OAUTH_TOKEN is not set; "
                              "create one with claude setup-token")
    elif not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        raise ConfigError("RESEARCH_AGENT_AUTH is api_key but ANTHROPIC_API_KEY is not set")


def agent_runtime() -> str:
    value = os.environ.get("RESEARCH_AGENT_RUNTIME", "").strip() or "claude_sdk"
    if value not in AGENT_RUNTIMES:
        raise ConfigError("RESEARCH_AGENT_RUNTIME must be claude_sdk")
    return value


def agent_models() -> dict[str, str]:
    return {tier: os.environ.get(f"RESEARCH_AGENT_MODEL_{tier.upper()}", "").strip() or model
            for tier, model in AGENT_MODELS.items()}


def run_budget_usd() -> float:
    try:
        budget = float(os.environ.get("RESEARCH_RUN_BUDGET_USD") or 50)
    except ValueError:
        budget = 0.0
    if not 0 < budget < float("inf"):
        raise ConfigError("RESEARCH_RUN_BUDGET_USD must be a number of dollars above 0")
    return budget


def parallel_steps() -> int:
    value = os.environ.get("RESEARCH_PARALLEL_STEPS", "").strip() or str(PARALLEL_STEPS)
    if not value.isdecimal() or int(value) < 1:
        raise ConfigError("RESEARCH_PARALLEL_STEPS must be a whole number of at least 1")
    return int(value)


def run_id_header() -> str:
    return os.environ.get("RESEARCH_RUN_ID_HEADER", "").strip() or "X-Research-Run"


def tools_url() -> str:
    return os.environ.get("RESEARCH_TOOLS_URL", "").strip() or "http://127.0.0.1:8321/mcp"


def agents_dir() -> Path:
    return _directory("RESEARCH_AGENTS_DIR", Path("service") / "agents")


def agent_state_dir() -> Path:
    return _directory("RESEARCH_AGENT_STATE_DIR", Path(".raw") / "agent-state")


def database_url() -> str:
    value = os.environ.get("RESEARCH_DATABASE_URL", "").strip()
    if not value:
        raise ConfigError("RESEARCH_DATABASE_URL must be set, such as postgresql://research:research@localhost:5432/research")
    return value


def documents_dir() -> Path:
    return _directory("RESEARCH_DOCUMENTS_DIR", Path(".raw") / "documents")


def sec_cache_dir() -> Path:
    return _directory("RESEARCH_SEC_CACHE_DIR", Path(".raw") / "sec")


def _directory(variable: str, default: Path) -> Path:
    value = os.environ.get(variable, "").strip()
    return Path(value) if value else Path.cwd() / default


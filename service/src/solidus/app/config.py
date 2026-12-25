import os
from pathlib import Path

PLACEHOLDER_USER_AGENT = "Your Name you@example.com"
AGENT_AUTHS = ("subscription", "api_key")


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


def database_url() -> str:
    value = os.environ.get("RESEARCH_DATABASE_URL", "").strip()
    if not value:
        raise ConfigError("RESEARCH_DATABASE_URL must be set, such as postgresql://research:research@localhost:5432/research")
    return value


def documents_dir() -> Path:
    return _directory("RESEARCH_DOCUMENTS_DIR", "documents")


def sec_cache_dir() -> Path:
    return _directory("RESEARCH_SEC_CACHE_DIR", "sec")


def _directory(variable: str, default_name: str) -> Path:
    value = os.environ.get(variable, "").strip()
    return Path(value) if value else Path.cwd() / ".raw" / default_name


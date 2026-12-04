import os
from pathlib import Path

PLACEHOLDER_USER_AGENT = "Your Name you@example.com"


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


def database_url() -> str:
    value = os.environ.get("RESEARCH_DATABASE_URL", "").strip()
    if not value:
        raise ConfigError("RESEARCH_DATABASE_URL must be set, such as postgresql://research:research@localhost:5432/research")
    return value


def workspace_root() -> Path:
    return Path(os.environ.get("RESEARCH_WORKSPACE") or Path.cwd())


def sec_cache_dir() -> Path:
    return workspace_root() / ".raw" / "sec"


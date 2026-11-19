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
    return int(os.environ.get("SR_YEARS_OF_HISTORY") or 10)


def workspace_root() -> Path:
    return Path(os.environ.get("RESEARCH_WORKSPACE") or Path.cwd())


def ticker_dir(subject: str) -> Path:
    return workspace_root() / "tickers" / subject


def database_path(subject: str) -> Path:
    return ticker_dir(subject) / f"{subject}.sqlite"


def sec_cache_dir() -> Path:
    return workspace_root() / ".raw" / "sec"


def documents_dir(subject: str) -> Path:
    return ticker_dir(subject) / ".raw" / "documents"

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from research_data.fetch.price_source import PriceSource
from research_data.fetch.sec_source import SecSource
from research_data.store.sqlite_store import SqliteStore


@dataclass(frozen=True)
class ServiceContext:
    workspace: Path
    sec: SecSource
    prices: PriceSource
    years: int
    now: Callable[[], datetime]

    def store(self, subject: str) -> SqliteStore:
        return SqliteStore(self.workspace / "tickers" / subject / f"{subject}.sqlite")

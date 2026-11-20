from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from research_data.domain.tickers import ticker_symbol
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

    def database_path(self, subject: str) -> Path:
        symbol = ticker_symbol(subject)
        return self.workspace / "tickers" / symbol / f"{symbol}.sqlite"

    def has_database(self, subject: str) -> bool:
        path = self.database_path(subject)
        return path.exists() and path.stat().st_size > 0

    def store(self, subject: str) -> SqliteStore:
        return SqliteStore(self.database_path(subject))

    def read_store(self, subject: str) -> SqliteStore:
        return SqliteStore.read_only(self.database_path(subject))

    def documents_dir(self, subject: str, ticker: str) -> Path:
        return self.workspace / "tickers" / ticker_symbol(subject) / ".raw" / "documents" / ticker_symbol(ticker)

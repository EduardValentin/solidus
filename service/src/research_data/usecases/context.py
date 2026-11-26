from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath

from research_data.domain.tickers import ticker_symbol
from research_data.fetch.price_source import PriceSource
from research_data.fetch.sec_source import SecSource
from research_data.fetch.web_source import WebSource
from research_data.store.sqlite_store import SqliteStore, holds_a_database
from research_data.usecases.ports import NotAResearchDatabase
from research_data.usecases.ports import WorkspaceFiles

SUBJECT_ROLE = "subject"


@dataclass(frozen=True)
class ServiceContext:
    workspace: Path
    sec: SecSource
    prices: PriceSource
    web: WebSource
    files: WorkspaceFiles
    years: int
    now: Callable[[], datetime]

    def database_path(self, subject: str) -> Path:
        symbol = ticker_symbol(subject)
        return self.workspace / "tickers" / symbol / f"{symbol}.sqlite"

    def has_database(self, subject: str) -> bool:
        return self._opened(subject, holds_a_database)

    def has_collected(self, subject: str) -> bool:
        if not self.has_database(subject):
            return False
        with closing(self.read_store(subject)) as store:
            return any(each.role == SUBJECT_ROLE for each in store.companies())

    def store(self, subject: str) -> SqliteStore:
        return self._opened(subject, SqliteStore)

    def read_store(self, subject: str) -> SqliteStore:
        return self._opened(subject, SqliteStore.read_only)

    def _opened[Opened](self, subject: str, open_at: Callable[[Path], Opened]) -> Opened:
        path = self.database_path(subject)
        try:
            return open_at(path)
        except NotAResearchDatabase as refusal:
            raise NotAResearchDatabase(path.relative_to(self.workspace)) from refusal

    def documents_dir(self, subject: str, ticker: str) -> PurePosixPath:
        return PurePosixPath("tickers", ticker_symbol(subject), ".raw", "documents", ticker_symbol(ticker))

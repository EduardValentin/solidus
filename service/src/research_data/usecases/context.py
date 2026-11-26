from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath

from research_data.domain.tickers import ticker_symbol
from research_data.usecases.ports import PriceSource, RawTables, SecSource, Storage, Store, StoreReader, WebSource, WorkspaceFiles

SUBJECT_ROLE = "subject"


@dataclass(frozen=True)
class ServiceContext:
    sec: SecSource
    prices: PriceSource
    web: WebSource
    files: WorkspaceFiles
    storage: Storage
    raw_tables: RawTables
    years: int
    now: Callable[[], datetime]

    def has_database(self, subject: str) -> bool:
        return self.storage.holds(subject)

    def has_collected(self, subject: str) -> bool:
        if not self.has_database(subject):
            return False
        with closing(self.read_store(subject)) as store:
            return any(each.role == SUBJECT_ROLE for each in store.companies())

    def store(self, subject: str) -> Store:
        return self.storage.open(subject)

    def read_store(self, subject: str) -> StoreReader:
        return self.storage.open_read_only(subject)

    def documents_dir(self, subject: str, ticker: str) -> str:
        return PurePosixPath("tickers", ticker_symbol(subject), ".raw", "documents", ticker_symbol(ticker)).as_posix()

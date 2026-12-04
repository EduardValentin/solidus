from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime

from research_data.domain.tickers import ticker_symbol
from research_data.usecases.ports import PriceSource, RawTables, SecSource, Storage, Store, StoreReader, WebSource, WorkspaceFiles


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

    def has_collected(self, ticker: str) -> bool:
        with closing(self.read_store()) as store:
            return any(each.company.ticker == ticker for each in store.companies())

    def store(self) -> Store:
        return self.storage.open()

    def read_store(self) -> StoreReader:
        return self.storage.open_read_only()


def documents_folder(ticker: str) -> str:
    return ticker_symbol(ticker)

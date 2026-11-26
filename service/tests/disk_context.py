from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from research_data.domain.tickers import ticker_symbol
from research_data.fetch.workspace_files import DiskWorkspaceFiles
from research_data.store.sqlite_storage import SqliteStorage
from research_data.usecases.context import ServiceContext
from research_data.usecases.ports import PriceSource, SecSource, WebSource


@dataclass(frozen=True)
class DiskContext(ServiceContext):
    workspace: Path

    def database_path(self, subject: str) -> Path:
        symbol = ticker_symbol(subject)
        return self.workspace / "tickers" / symbol / f"{symbol}.sqlite"


def disk_context(workspace: Path, sec: SecSource, prices: PriceSource, web: WebSource, years: int,
                 now: Callable[[], datetime]) -> DiskContext:
    storage = SqliteStorage(workspace)
    return DiskContext(sec, prices, web, DiskWorkspaceFiles(workspace), storage, storage, years, now, workspace)

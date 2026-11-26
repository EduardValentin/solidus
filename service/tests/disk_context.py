from dataclasses import dataclass
from pathlib import Path

from research_data.domain.tickers import ticker_symbol
from research_data.fetch.workspace_files import DiskWorkspaceFiles
from research_data.store.sqlite_storage import SqliteStorage
from research_data.usecases.context import ServiceContext


@dataclass(frozen=True)
class DiskContext(ServiceContext):
    workspace: Path

    def database_path(self, subject: str) -> Path:
        symbol = ticker_symbol(subject)
        return self.workspace / "tickers" / symbol / f"{symbol}.sqlite"


def disk_context(workspace: Path, sources: ServiceContext) -> DiskContext:
    storage = SqliteStorage(workspace)
    return DiskContext(
        sec=sources.sec, prices=sources.prices, web=sources.web, files=DiskWorkspaceFiles(workspace),
        storage=storage, raw_tables=storage, years=sources.years, now=sources.now, workspace=workspace)

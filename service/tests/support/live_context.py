from dataclasses import dataclass
from pathlib import Path

from support.postgres_database import fresh_database
from solidus.storage.files.workspace import DiskWorkspaceFiles
from solidus.storage.postgres.company_store import PostgresStorage
from solidus.storage.postgres.connection import PooledConnections
from solidus.collection.usecases.context import ServiceContext


@dataclass(frozen=True)
class LiveContext(ServiceContext):
    documents: Path


def postgres_live_context(sources: ServiceContext, documents: Path, database_suffix: str) -> LiveContext:
    storage = PostgresStorage(PooledConnections(fresh_database(database_suffix)))
    return LiveContext(
        sec=sources.sec, prices=sources.prices, web=sources.web, files=DiskWorkspaceFiles(documents),
        storage=storage, raw_tables=storage, years=sources.years, now=sources.now,
        parser=sources.parser, renderer=sources.renderer, diagnostics=sources.diagnostics, documents=documents)

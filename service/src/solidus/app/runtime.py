from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime

from solidus.app import config
from solidus.app.diagnostics import LoggingDiagnostics
from solidus.reports.tables.facade import TableRenderer
from solidus.sources.price.facade import YahooPriceSource
from solidus.sources.sec.fetch.facade import HttpSecSource, RawCache, SecHttp
from solidus.sources.sec.parse.facade import SecParser
from solidus.sources.web.facade import HttpWebSource
from solidus.storage.files.facade import DiskWorkspaceFiles
from solidus.storage.postgres.facade import connect, migrate, PooledConnections, PostgresStorage
from solidus.collection.usecases.facade import ContextOperations, ServiceContext
from solidus.collection.ports.facade import CollectionOperations, Store


def build_context() -> ServiceContext:
    user_agent = config.sec_user_agent()
    storage = PostgresStorage(PooledConnections(config.database_url()))
    return ServiceContext(
        sec=HttpSecSource(SecHttp(user_agent, RawCache(config.sec_cache_dir()))),
        prices=YahooPriceSource(),
        web=HttpWebSource(),
        files=DiskWorkspaceFiles(config.documents_dir()),
        storage=storage,
        raw_tables=storage,
        years=config.years_of_history(),
        now=lambda: datetime.now(UTC),
        parser=SecParser(),
        renderer=TableRenderer(),
        diagnostics=LoggingDiagnostics(),
    )


def build_operations() -> CollectionOperations:
    return ContextOperations(build_context())


@contextmanager
def open_store() -> Iterator[Store]:
    connections = PooledConnections(config.database_url())
    try:
        with closing(PostgresStorage(connections).open()) as store:
            yield store
    finally:
        connections.close()


def migrate_database() -> list[str]:
    with connect(config.database_url()) as connection:
        return migrate(connection)

from datetime import UTC, datetime

from research_data import config
from research_data.fetch.price_source import YahooPriceSource
from research_data.fetch.raw_cache import RawCache
from research_data.fetch.sec_http import SecHttp
from research_data.fetch.sec_source import HttpSecSource
from research_data.fetch.web_source import HttpWebSource
from research_data.fetch.workspace_files import DiskWorkspaceFiles
from research_data.store.postgres.connection import connect
from research_data.store.postgres.migrate import migrate
from research_data.store.sqlite_storage import SqliteStorage
from research_data.usecases.context import ServiceContext
from research_data.usecases.context_operations import ContextOperations
from research_data.usecases.operations import CollectionOperations


def build_context() -> ServiceContext:
    workspace = config.workspace_root()
    storage = SqliteStorage(workspace)
    return ServiceContext(
        sec=HttpSecSource(SecHttp(config.sec_user_agent(), RawCache(config.sec_cache_dir()))),
        prices=YahooPriceSource(),
        web=HttpWebSource(),
        files=DiskWorkspaceFiles(workspace),
        storage=storage,
        raw_tables=storage,
        years=config.years_of_history(),
        now=lambda: datetime.now(UTC),
    )


def build_operations() -> CollectionOperations:
    return ContextOperations(build_context())


def migrate_database() -> list[str]:
    with connect(config.database_url()) as connection:
        return migrate(connection)

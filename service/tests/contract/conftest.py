from datetime import UTC, datetime

import pytest

from disk_context import disk_context
from research_data.config import ConfigError, sec_user_agent
from research_data.fetch.price_source import YahooPriceSource
from research_data.fetch.raw_cache import RawCache
from research_data.fetch.sec_http import SecHttp
from research_data.fetch.sec_source import HttpSecSource
from research_data.fetch.web_source import HttpWebSource
from research_data.fetch.workspace_files import DiskWorkspaceFiles
from research_data.store.sqlite_storage import SqliteStorage
from research_data.usecases.context import ServiceContext


@pytest.fixture(scope="session")
def live_context(tmp_path_factory) -> ServiceContext:
    try:
        user_agent = sec_user_agent()
    except ConfigError:
        pytest.skip("the live suite calls the SEC and needs SR_SEC_USER_AGENT set to a real name and email")
    workspace = tmp_path_factory.mktemp("workspace")
    storage = SqliteStorage(workspace)
    sources = ServiceContext(
        sec=HttpSecSource(SecHttp(user_agent, RawCache(workspace / ".raw" / "sec"))),
        prices=YahooPriceSource(),
        web=HttpWebSource(),
        files=DiskWorkspaceFiles(workspace),
        storage=storage,
        raw_tables=storage,
        years=1,
        now=lambda: datetime.now(UTC),
    )
    return disk_context(workspace, sources)


@pytest.fixture(scope="session")
def live_source(live_context) -> HttpSecSource:
    return live_context.sec

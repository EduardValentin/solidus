from datetime import UTC, datetime

import pytest

from support.live_context import postgres_live_context
from solidus.app.config import ConfigError, sec_user_agent
from solidus.app.diagnostics import LoggingDiagnostics
from solidus.reports.tables.facade import TableRenderer
from solidus.sources.sec.parse.facade import SecParser
from solidus.sources.price.source import YahooPriceSource
from solidus.sources.sec.fetch.cache import RawCache
from solidus.sources.sec.fetch.http import SecHttp
from solidus.sources.sec.fetch.source import HttpSecSource
from solidus.sources.web.source import HttpWebSource
from solidus.collection.usecases.context import ServiceContext


@pytest.fixture(scope="session")
def live_context(tmp_path_factory) -> ServiceContext:
    try:
        user_agent = sec_user_agent()
    except ConfigError:
        pytest.skip("the live suite calls the SEC and needs SR_SEC_USER_AGENT set to a real name and email")
    sources = ServiceContext(
        sec=HttpSecSource(SecHttp(user_agent, RawCache(tmp_path_factory.mktemp("sec")))),
        prices=YahooPriceSource(),
        web=HttpWebSource(),
        files=None,
        storage=None,
        raw_tables=None,
        years=1,
        now=lambda: datetime.now(UTC),
        parser=SecParser(),
        renderer=TableRenderer(),
        diagnostics=LoggingDiagnostics(),
    )
    return postgres_live_context(sources, tmp_path_factory.mktemp("documents"), "_live")


@pytest.fixture(scope="session")
def live_source(live_context) -> HttpSecSource:
    return live_context.sec

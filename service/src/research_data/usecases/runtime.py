from datetime import UTC, datetime

from research_data import config
from research_data.fetch.price_source import YahooPriceSource
from research_data.fetch.raw_cache import RawCache
from research_data.fetch.sec_http import SecHttp
from research_data.fetch.sec_source import HttpSecSource
from research_data.usecases.context import ServiceContext


def build_context() -> ServiceContext:
    return ServiceContext(
        workspace=config.workspace_root(),
        sec=HttpSecSource(SecHttp(config.sec_user_agent(), RawCache(config.sec_cache_dir()))),
        prices=YahooPriceSource(),
        years=config.years_of_history(),
        now=lambda: datetime.now(UTC),
    )

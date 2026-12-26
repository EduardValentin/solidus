from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from fakes import InMemoryResearchStore, InMemoryStorage
from fakes.verdict_inputs import FakeVerdictInputs, SETTLED_PROJECTION
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import (
    Company,
    InsiderTransaction,
    LineItemValue,
    TextFigure,
)
from solidus.research_items.usecases.facade import ResearchPorts

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
MILLION = 1_000_000.0


def line_item(name, period_type, year, quarter, value):
    end = date(year, 3 * quarter if quarter else 12, 28)
    return LineItemValue(name, period_type, year, quarter, end, value, "resolved", None, "")


def text_figure(name, period, value, unit):
    return TextFigure(name, period, value, unit, "MINI/release.txt", "as quoted", "0" * 64)


@pytest.fixture
def ports():
    storage = InMemoryStorage()
    with closing(storage.open()) as store, store.transaction():
        for ticker in ("MINI", "PEER"):
            store.upsert_company(Company(ticker, "0000000002", f"{ticker} Corp", "1231"), NOW)
        store.link_peer("MINI", "PEER")
        store.replace_values("MINI", [
            line_item("revenue", "FY", 2024, None, 800 * MILLION),
            line_item("revenue", "FY", 2025, None, 900 * MILLION),
            line_item("revenue", "Q", 2025, 4, 230 * MILLION),
            line_item("revenue", "Q", 2026, 1, 240 * MILLION),
            line_item("revenue", "Q", 2026, 2, None),
            line_item("revenue", "TTM", 2026, 1, 917 * MILLION),
        ])
        store.replace_values("PEER", [
            line_item("revenue", "FY", 2024, None, 500 * MILLION),
            line_item("revenue", "FY", 2025, None, 555 * MILLION),
        ])
        store.replace_insider_transactions("MINI", [
            InsiderTransaction("Jane Doe", "Director", date(2026, 3, 1), "P", "acquired", 100.0, 81.37, True)])
        store.add_text_figure("MINI", text_figure("capex_guidance", "FY2026", 64 * MILLION, "USD"))
        store.add_text_figure("MINI", text_figure("store_target", "by 2030", 73 * MILLION, "USD"))
    return ResearchPorts(InMemoryResearchStore(), storage, store_figure_sources, lambda: NOW,
                         lambda company: range(200), FakeVerdictInputs(MINI=SETTLED_PROJECTION))

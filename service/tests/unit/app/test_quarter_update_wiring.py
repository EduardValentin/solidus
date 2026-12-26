from contextlib import closing
from datetime import date, datetime, UTC

import pytest

from fakes import InMemoryResearchStore, InMemoryStorage
from fakes.kpi_store import InMemoryKpiStore
from solidus.app.runtime import loaded_research, quarter_ports
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import Company, KpiDefinition, LineItemValue
from solidus.kpis.usecases.facade import KpiPorts
from solidus.research_items.usecases.facade import ResearchPorts


class Research:
    """Answers one item a page, as `read_research` pages."""

    def read_research(self, *, company: str, include_text: bool, limit: int, offset: int) -> dict:
        items = [{"item": "section:business"}, {"item": "section:risks"}]
        return {"latest": None, "items": items[offset:offset + 1], "more": 1 - offset}


def test_the_research_of_a_loaded_company_is_every_page_of_it():
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.register_company(Company("NKE", "0000000002", "NIKE, Inc.", "0531"))
        store.register_company(Company("LULU", "0000000003", "Lulu", "0131"))
        store.mark_loaded("NKE", datetime(2026, 12, 25, tzinfo=UTC))

    assert loaded_research(storage, Research(), "NKE") == {
        "company": "NKE", "latest": None, "items": [{"item": "section:business"}, {"item": "section:risks"}]}
    assert loaded_research(storage, Research(), "LULU") is None
    assert loaded_research(storage, Research(), "DECK") is None


def _quarter(number: int, value: float | None) -> LineItemValue:
    end = date(2026, 3 * number, 28)
    return LineItemValue("revenue", "Q", 2026, number, end, value, "resolved", None, "")


def _ports():
    storage = InMemoryStorage()
    with closing(storage.open()) as store, store.transaction():
        store.upsert_company(Company("NKE", "0000000002", "NIKE, Inc.", "0531"), datetime(2026, 12, 25, tzinfo=UTC))
        store.replace_values("NKE", [_quarter(1, 1.0), _quarter(2, 1.0), _quarter(3, None)])
    kpis = InMemoryKpiStore()
    kpis.save_definition(KpiDefinition("NKE", "stores_opened", "Stores opened", "Stores opened in the quarter.",
                                       "count", "Q", "press_release"))
    research = ResearchPorts(InMemoryResearchStore(), storage, store_figure_sources, lambda: datetime.now(UTC),
                             lambda company: (), None)
    return quarter_ports(research, None, KpiPorts(kpis, storage, lambda company, document: None))


def test_a_quarter_update_reads_the_latest_reported_quarter_and_the_kpis_waiting_for_it():
    ports = _ports()

    assert ports.latest_quarter("NKE") == "FY2026Q2"
    assert ports.kpis_waiting("NKE") == [("stores_opened", "Stores opened")]


@pytest.mark.parametrize("limit, budget", [("2", 2.0), ("40", 5.0)])
def test_the_budget_of_a_quarter_update_is_capped_by_the_run_budget(monkeypatch, limit, budget):
    monkeypatch.setenv("RESEARCH_RUN_BUDGET_USD", limit)

    assert _ports().budget_usd == budget

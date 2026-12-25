from contextlib import closing
from datetime import UTC, datetime

from fakes import InMemoryStorage
from solidus.explanations.usecases.facade import entries, ExplanationService, KpiMeanings
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.kernel.facade import Company, FigurePoint, FigureSeries, KpiDefinition

STORES = KpiDefinition("MINI", "stores_opened", "Stores opened", "New stores in the year.", "count", "FY", "10-K")


class KpiSource:
    name = "kpi"

    def series(self, address) -> FigureSeries | None:
        return FigureSeries(address, "Stores opened", "count", (FigurePoint(2025, None, None, 12.0, "resolved"),))

    def addresses(self, company: str) -> list[FigureSeries]:
        return []


def explain(definition) -> dict:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), datetime(2026, 12, 6, tzinfo=UTC))
    service = ExplanationService(storage, lambda reader: (*store_figure_sources(reader), KpiSource()),
                                 (KpiMeanings(definition),))
    return service.explain_figure(ticker="MINI", source="kpi", name="stores_opened", period_type="FY")


def test_a_kpi_is_explained_by_its_label_and_meaning():
    asked = []

    def definition(company: str, name: str) -> KpiDefinition:
        asked.append((company, name))
        return STORES

    found = explain(definition)

    assert asked == [("MINI", "stores_opened")]
    assert found["label"] == "Stores opened"
    assert found["entry"] == {"what": "New stores in the year.", "why_it_matters": None, "watch_out": None}
    assert KpiMeanings(definition).meaning("MINI", "stores_opened").label == "Stores opened"


def test_an_unknown_kpi_falls_back_to_the_source_entry():
    found = explain(lambda company, name: None)

    assert found["entry"]["what"] == entries("source")["kpi"].what

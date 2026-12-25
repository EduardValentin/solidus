from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from fakes import InMemoryStorage
from fakes.kpi_store import InMemoryKpiStore
from solidus.collection.ports.facade import CompanyDocumentRefused
from solidus.kernel.facade import Company, CompanyDocument, LineItemValue
from solidus.kpis.usecases.facade import KpiPorts, KpiService

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)


class Documents:
    def __init__(self) -> None:
        self.saved: dict[str, CompanyDocument] = {}

    def add(self, path: str, text: str, kind: str | None) -> None:
        self.saved[path] = CompanyDocument(path, text, kind)

    def __call__(self, ticker: str, document: str) -> CompanyDocument:
        if not document.startswith(f"{ticker}/"):
            raise CompanyDocumentRefused("the document is not under the company's documents folder")
        return self.saved[document]


def line_item(period_type, year, quarter, end, value=1.0):
    return LineItemValue("revenue", period_type, year, quarter, end, value, "resolved", None, "")


@pytest.fixture
def storage():
    storage = InMemoryStorage()
    with closing(storage.open()) as store, store.transaction():
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), NOW)
        store.mark_loaded("MINI", NOW)
        store.register_company(Company("LATER", "0000000003", "Later Corp", "1231"))
        store.replace_values("MINI", [
            line_item("FY", 2025, None, date(2025, 12, 31)),
            line_item("Q", 2026, 1, date(2026, 3, 31)),
            line_item("Q", 2026, 2, date(2026, 6, 30)),
            line_item("Q", 2026, 3, date(2026, 9, 30), None),
            line_item("TTM", 2026, 2, date(2026, 6, 30)),
        ])
    return storage


@pytest.fixture
def documents():
    return Documents()


@pytest.fixture
def kpi_store():
    return InMemoryKpiStore()


@pytest.fixture
def service(kpi_store, storage, documents):
    return KpiService(KpiPorts(kpi_store, storage, documents))


@pytest.fixture
def define(service):
    def define(name="stores_opened", **changes):
        request = {"company": "MINI", "name": name, "label": "Stores opened",
                   "meaning": "Stores opened in the period.", "unit": "count", "period_type": "Q",
                   "where_reported": "press_release"}
        return service.define_kpi(**{**request, **changes})
    return define

from contextlib import closing
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from fakes import InMemoryStorage, operations_with
from solidus.explanations.ports.facade import ENTRY_KINDS
from solidus.explanations.usecases.facade import entries, ExplanationService
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.figures.facade import compute_metrics
from solidus.interfaces.http.app import build_app
from solidus.kernel.facade import Company, LineItemValue

EXPLAIN = "/api/companies/{ticker}/figures/explain"
LIST = "/api/explanations"


@pytest.fixture
def explanations() -> ExplanationService:
    storage = InMemoryStorage()
    values = [LineItemValue(name, "FY", year, None, date(year, 12, 31), value, "resolved", None, "")
              for year in (2023, 2024, 2025)
              for name, value in (("operating_income", 30.0), ("revenue", 200.0))]
    with closing(storage.open()) as store:
        for ticker, cik in (("MINI", "0000000002"), ("PEER", "0000000003")):
            store.upsert_company(Company(ticker, cik, f"{ticker} Corp", "1231"), datetime(2026, 12, 6, tzinfo=UTC))
        store.replace_values("MINI", values)
        store.replace_metrics("MINI", compute_metrics(values))
        store.link_peer("MINI", "PEER")
    return ExplanationService(storage, store_figure_sources, ())


@pytest.fixture
def client(explanations) -> TestClient:
    return TestClient(build_app(operations_with(explanations=explanations), allowed_hosts=("testserver",)))


def test_each_route_declares_its_answer(client):
    paths = client.get("/openapi.json").json()["paths"]
    declared = {path: paths[path]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
                for path in (EXPLAIN, LIST)}
    assert declared == {EXPLAIN: {"$ref": "#/components/schemas/ExplainedFigure"},
                        LIST: {"$ref": "#/components/schemas/ExplanationList"}}


@pytest.mark.parametrize("source, name", [("metric", "operating_margin_pct"), ("line_item", "revenue")])
def test_the_declared_answer_keeps_every_field(client, explanations, source, name):
    response = client.get("/api/companies/MINI/figures/explain", params={"source": source, "name": name})

    assert response.status_code == 200
    assert response.json() == explanations.explain_figure(ticker="MINI", source=source, name=name, period_type="FY")


@pytest.mark.parametrize("kind", ENTRY_KINDS)
def test_the_declared_list_keeps_every_field(client, explanations, kind):
    response = client.get(LIST, params={"kind": kind})

    assert response.json() == explanations.list_explanations(kind=kind, limit=50, offset=0)


def test_an_unknown_kind_lists_the_kinds(client):
    response = client.get(LIST, params={"kind": "statuses"})

    assert (response.status_code, response.json()) == (400, {
        "error": "statuses is not a kind of explanation; use one of line_item, metric, breakdown, source, "
                 "panel_type, judgment_level, status"})


def test_the_list_is_bounded_and_says_how_many_more(client):
    page = client.get(LIST, params={"kind": "status", "limit": 4}).json()
    refused = client.get(LIST, params={"kind": "status", "limit": 201})

    assert (len(page["entries"]), page["more"]) == (4, len(entries("status")) - 4)
    assert (refused.status_code, refused.json()) == (400, {"error": "limit must be between 1 and 200"})

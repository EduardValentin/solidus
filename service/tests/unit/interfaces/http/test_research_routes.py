from contextlib import closing
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from fakes import InMemoryResearchStore, InMemoryStorage, RecordingOperations, operations_with
from fakes.verdict_inputs import FakeVerdictInputs
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.interfaces.http.app import build_app
from solidus.kernel.facade import Company, LineItemValue
from solidus.research_items.ports.facade import ItemRefused
from solidus.research_items.usecases.facade import ResearchPorts, ResearchService

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
RESEARCH = "/api/companies/MINI/research"
SECTIONS = "/api/companies/MINI/sections"
JUDGMENTS = "/api/companies/MINI/judgments"
ON_BALANCE_SHEET = {"target": "statement:balance_sheet", "level": "watch", "text": "Debt is rising.",
                    "sources": [{"kind": "table", "ref": "balance_sheet", "note": "long-term debt"}]}


def client_of(research):
    return TestClient(build_app(operations_with(research=research), allowed_hosts=("testserver",)))


@pytest.fixture
def client():
    storage = InMemoryStorage()
    with closing(storage.open()) as store, store.transaction():
        store.upsert_company(Company("MINI", "0000000002", "MINI Corp", "1231"), NOW)
        store.replace_values("MINI", [
            LineItemValue("revenue", "FY", 2025, None, date(2025, 12, 28), 900_000_000.0, "resolved", None, "")])
    return client_of(ResearchService(
        ResearchPorts(InMemoryResearchStore(), storage, store_figure_sources, lambda: NOW, lambda company: (),
                      FakeVerdictInputs())))


def test_a_refused_save_is_a_422_with_every_reason():
    research = RecordingOperations()
    research.failure = ItemRefused(["first reason", "second reason"])

    response = client_of(research).put(SECTIONS, json={"key": "swot", "body": ""})

    assert response.status_code == 422
    assert response.json() == {"error": "first reason; second reason", "reasons": ["first reason", "second reason"]}


def test_a_save_with_findings_is_a_200_with_them(client):
    response = client.put(SECTIONS, json={"key": "business", "body": "Sales were $7 million."})

    assert response.status_code == 200
    saved = response.json()
    assert saved["status"] == "has_findings" and saved["item"] == "section:business"
    assert [(finding["rule"], finding["line"]) for finding in saved["findings"]] == [("unsupported_figure", 1)]


def test_a_source_without_a_kind_or_a_ref_gets_the_services_refusal(client):
    response = client.put(JUDGMENTS, json={**ON_BALANCE_SHEET, "sources": [{}]})

    assert response.status_code == 422
    assert response.json()["reasons"] == ["source 1: kind must be one of figure, document, table"]


def test_a_judgment_is_saved_confirmed_and_read_back(client):
    assert client.put(JUDGMENTS, json=ON_BALANCE_SHEET).json()["level"] == "watch"
    confirmed = client.post(f"{JUDGMENTS}/confirm", json={"target": "statement:balance_sheet"}).json()
    read = client.get(f"{RESEARCH}/item", params={"item": "judgment:statement:balance_sheet"}).json()

    assert confirmed["confirmed_at"] == "2026-12-06T12:00:00+00:00"
    assert read["sources"] == ON_BALANCE_SHEET["sources"] and read["text"] == "Debt is rising."


def test_the_list_leaves_out_text_unless_asked(client):
    listed = client.get(RESEARCH, params={"limit": 2}).json()
    detailed = client.get(RESEARCH, params={"limit": 1, "include_text": True}).json()

    assert listed["latest"] == {"period_end": "2025-12-28", "annual_fiscal_year": 2025}
    assert listed["more"] > 0 and not {"text", "sources", "findings", "fields"} & set(listed["items"][0])
    assert listed["items"][0]["state"] == "missing" and listed["items"][0]["level"] is None
    assert detailed["items"][0]["text"] is None and detailed["items"][0]["findings"] == []


def test_each_route_declares_its_answer(client):
    paths = client.get("/openapi.json").json()["paths"]
    declared = {
        ("put", "/api/companies/{ticker}/sections"): "SavedItem",
        ("put", "/api/companies/{ticker}/judgments"): "SavedJudgment",
        ("post", "/api/companies/{ticker}/judgments/confirm"): "ConfirmedJudgment",
        ("get", "/api/companies/{ticker}/research"): "ResearchList",
        ("get", "/api/companies/{ticker}/research/item"): "ResearchItem",
    }
    for (method, path), model in declared.items():
        schema = paths[path][method]["responses"]["200"]["content"]["application/json"]["schema"]
        assert schema["$ref"].rsplit("/", 1)[1] == model, path

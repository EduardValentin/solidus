import inspect
import json
import logging
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path

import anyio
import pytest
from fastapi.testclient import TestClient
from mcp import Client

from fakes import (
    FakeSecSource,
    InMemoryJobQueue,
    InMemoryStorage,
    RecordingOperations,
    RecordingRunScope,
    operations_with,
    tool_endpoint,
    tool_server,
)
from solidus.app import config
from solidus.app.runtime import recheck_statements
from support.mini_company import MINI_ACCESSION
from solidus.app.__main__ import main
from solidus.app.config import PLACEHOLDER_USER_AGENT
from solidus.interfaces.http.app import build_app
from solidus.collection.usecases import prices, read
from solidus.collection.usecases.service import ContextOperations
from solidus.companies.usecases.facade import CompanyPorts, CompanyService
from solidus.sources.sec.parse.facade import SecParser
from solidus.collection.ports.operations import DEFAULT_ROWS
from solidus.collection.ports.errors import DatabaseBusy, UnknownTable
from solidus.collection.ports.sources import SecUnavailable, WebPage
from solidus.companies.ports.facade import LoadRefused, NotFound
from solidus.explanations.ports.facade import DEFAULT_ENTRIES
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.research_items.ports.facade import DocumentRefused, ItemRefused
from solidus.kernel.facade import BreakdownFigure, Company, LineItemValue, ProjectionRefused
from solidus.projections.ports.facade import NoProjection

DOCUMENT = "MINI/press-release-2025-12-31.md"
PASSAGE = "Revenue for the year was $1,000 million, up from the year before."
COMPANY = "/api/companies/MINI"
COMPANY_PATH = "/api/companies/{ticker}"
TEST_HOSTS = ("testserver", "localhost", "127.0.0.1")
COMPOSE = Path(__file__).parents[5] / "compose.yaml"
ROUTES = {
    ("get", "/api/companies/{ticker}/documents"),
    ("get", "/api/companies/{ticker}/documents/search"),
    ("get", "/api/companies/{ticker}/documents/view"),
    ("get", "/api/companies/{ticker}/documents/lines"),
    ("get", "/api/health"),
    ("post", "/api/companies/{ticker}/collect"),
    ("post", "/api/companies/{ticker}/documents/collect"),
    ("post", "/api/companies/{ticker}/price/collect"),
    ("get", "/api/companies/{ticker}/statements/{statement}/{fiscal_year}/as-filed"),
    ("get", "/api/companies/{ticker}/gap-sources/{group}"),
    ("post", "/api/companies/{ticker}/mappings"),
    ("post", "/api/companies/{ticker}/gap-resolutions"),
    ("post", "/api/companies/{ticker}/not-reported"),
    ("post", "/api/companies/{ticker}/no-breakdown"),
    ("post", "/api/companies/{ticker}/text-figures"),
    ("get", "/api/tables/{table}"),
    ("post", "/api/companies/{ticker}/breakdowns"),
    ("get", "/api/companies/{ticker}/report-tables/{table}"),
    ("post", "/api/companies/{ticker}/web-documents"),
    ("get", "/api/companies"),
    ("get", "/api/companies/search"),
    ("post", "/api/companies/{ticker}/load"),
    ("post", "/api/companies/{ticker}/refresh"),
    ("get", "/api/companies/{ticker}"),
    ("put", "/api/companies/{ticker}/favourite"),
    ("put", "/api/companies/{ticker}/peers/{peer}"),
    ("delete", "/api/companies/{ticker}/peers/{peer}"),
    ("get", "/api/jobs/{id}"),
    ("get", "/api/companies/{ticker}/figures"),
    ("post", "/api/figures/resolve"),
    ("get", "/api/companies/{ticker}/figures/explain"),
    ("get", "/api/explanations"),
    ("get", "/api/companies/{ticker}/layout"),
    ("get", "/api/companies/{ticker}/layout/lines"),
    ("put", "/api/companies/{ticker}/layout"),
    ("get", "/api/companies/{ticker}/panels/{id}/data"),
    ("post", "/api/companies/{ticker}/panels"),
    ("put", "/api/companies/{ticker}/panels/{id}"),
    ("delete", "/api/companies/{ticker}/panels/{id}"),
    ("get", "/api/layout-templates"),
    ("get", "/api/layout-templates/{id}"),
    ("post", "/api/layout-templates"),
    ("put", "/api/layout-templates/{id}"),
    ("delete", "/api/layout-templates/{id}"),
    ("put", "/api/companies/{ticker}/layout-template"),
    ("post", "/api/companies/{ticker}/layout/save-as-template"),
    ("put", "/api/companies/{ticker}/sections"),
    ("put", "/api/companies/{ticker}/judgments"),
    ("post", "/api/companies/{ticker}/judgments/confirm"),
    ("get", "/api/companies/{ticker}/research"),
    ("get", "/api/companies/{ticker}/research/item"),
    ("put", "/api/companies/{ticker}/verdict"),
    ("get", "/api/companies/{ticker}/verdict"),
    ("put", "/api/companies/{ticker}/projection"),
    ("put", "/api/companies/{ticker}/projection/cases/{case}/values"),
    ("put", "/api/companies/{ticker}/projection/reasoning"),
    ("post", "/api/companies/{ticker}/projection/settle"),
    ("get", "/api/companies/{ticker}/projection"),
    ("get", "/api/companies/{ticker}/projection/tracking"),
    ("get", "/api/projections"),
    ("post", "/api/runs"),
    ("get", "/api/runs"),
    ("get", "/api/runs/{run_id}"),
    ("get", "/api/run-kinds"),
    ("get", "/api/runs/{run_id}/events"),
    ("get", "/api/runs/{run_id}/events/stream"),
    ("post", "/api/runs/{run_id}/cancel"),
    ("get", "/api/usage"),
    ("get", "/api/companies/{ticker}/quarter-update"),
    ("put", "/api/companies/{ticker}/kpis/{name}"),
    ("post", "/api/companies/{ticker}/kpis/{name}/values"),
    ("get", "/api/companies/{ticker}/kpis"),
    ("post", "/api/companies/{ticker}/kpis/read-by-rule"),
    ("post", "/api/runs/{run_id}/continue"),
    ("post", "/api/companies/{ticker}/thread"),
    ("post", "/api/companies/{ticker}/thread/{message_id}/retry"),
    ("get", "/api/companies/{ticker}/thread"),
    ("get", "/api/companies/{ticker}/notebook"),
    ("post", "/api/companies/{ticker}/notebook"),
}
WEB_ADDRESS = "https://investor.mini.example.com/q4-2025-call"
CALL = "<p>" + "Operator: welcome to the fourth quarter call of the year. " * 10 + "</p>"
NORTH_SOUTH = [{"name": "North", "tags": ["mini:NorthMember"]}, {"name": "South", "tags": ["mini:SouthMember"]}]


@pytest.fixture
def client(context_mini):
    return TestClient(build_app(operations_with(collection=ContextOperations(context_mini)), allowed_hosts=TEST_HOSTS))


@pytest.fixture
def collected_client(collected_mini):
    return TestClient(build_app(operations_with(collection=ContextOperations(collected_mini)), allowed_hosts=TEST_HOSTS))



def mcp_call(context, name, arguments):
    async def call():
        async with Client(tool_server(operations_with(collection=ContextOperations(context)))) as mcp_client:
            result = await mcp_client.call_tool(name, arguments)
        assert not result.is_error
        return result.structured_content

    return anyio.run(call)


def write_document(context):
    context.files.save(DOCUMENT, PASSAGE)


def test_collect_returns_the_same_receipt_as_the_use_case(client):
    body = client.post("/api/companies/MINI/collect").json()
    assert body["status"] == "complete_with_gaps" and {i["name"] for i in body["line_items"]} >= {"revenue"}


def test_a_failed_collection_is_a_200_with_a_failed_receipt(client):
    assert client.post("/api/companies/NOPE/collect").json()["status"] == "failed"


def test_unknown_table_is_a_404(client):
    assert client.get("/api/tables/master?ticker=MINI").status_code == 404


def test_a_rejected_mapping_is_a_200_that_says_why(client):
    client.post("/api/companies/MINI/collect")
    body = client.post("/api/companies/MINI/mappings",
                       json={"line_item": "short_term_investments", "expression": "us-gaap:Revenues"}).json()
    assert body["accepted"] is False and body["reasons"]


def test_health_says_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200 and response.json() == {"status": "ok"}


def test_collect_documents_returns_the_document_receipt(client):
    response = client.post(f"{COMPANY}/documents/collect")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"status", "written", "missing", "reason"} and body["written"]


def test_collect_price_returns_the_quote_date(client):
    response = client.post(f"{COMPANY}/price/collect")
    assert response.status_code == 200
    assert response.json() == {"status": "complete", "as_of": "2026-11-18", "source": "fake"}


def test_statement_as_filed_returns_the_rows(collected_client):
    response = collected_client.get(f"{COMPANY}/statements/income/2025/as-filed")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"rows"} and body["rows"][0]["concept"] == "us-gaap:Revenues"


def test_an_accepted_mapping_returns_values_by_fiscal_year(collected_client):
    response = collected_client.post(f"{COMPANY}/mappings", json={
        "line_item": "short_term_investments", "expression": "mini:TreasuryBillsCurrent"})
    assert response.status_code == 200
    assert response.json() == {"accepted": True, "reasons": [], "values": {"2024": 100.0, "2025": 200.0},
                               "labels": {"mini:TreasuryBillsCurrent": "Treasury bills"}}


def test_record_text_figure_stores_a_quoted_figure(collected_mini, collected_client):
    write_document(collected_mini)
    response = collected_client.post(f"{COMPANY}/text-figures", json={
        "name": "revenue", "period": "FY2025", "number_as_written": "1,000", "scale": "millions", "unit": "USD",
        "document": DOCUMENT, "passage": PASSAGE})
    assert response.status_code == 200
    assert response.json() == {"stored": True, "reason": None, "value": 1_000_000_000.0}


def test_a_refused_text_figure_is_a_200_that_says_why(collected_mini, collected_client):
    write_document(collected_mini)
    response = collected_client.post(f"{COMPANY}/text-figures", json={
        "name": "revenue", "period": "FY2025", "number_as_written": "2,000", "scale": "millions", "unit": "USD",
        "document": DOCUMENT, "passage": PASSAGE, "scale_passage": None})
    assert response.status_code == 200
    body = response.json()
    assert body["stored"] is False and body["reason"]


def test_table_read_returns_a_page(collected_client):
    response = collected_client.get("/api/tables/income_statement?ticker=MINI",
                                    params={"ticker": "MINI", "line_item": "revenue", "fiscal_year": 2025})
    assert response.status_code == 200
    body = response.json()
    assert body["table"] == "income_statement" and body["row_count"] == 1 and body["truncated"] is False
    assert body["rows"][0]["value"] == 1000.0 and body["rows"][0]["fiscal_year"] == 2025


def test_table_read_pages_through_query_parameters(collected_client):
    path = "/api/tables/income_statement?ticker=MINI"
    everything = collected_client.get(path).json()
    total = everything["row_count"]
    assert total > 3 and len(everything["rows"]) == total
    page = collected_client.get(path, params={"limit": 2, "offset": 1}).json()
    assert page == {"table": "income_statement", "rows": everything["rows"][1:3], "row_count": total,
                    "truncated": True}
    last = collected_client.get(path, params={"limit": 2, "offset": total - 2}).json()
    assert last["rows"] == everything["rows"][-2:] and last["truncated"] is False
    smallest = collected_client.get(path, params={"limit": 0}).json()
    assert smallest["rows"] == everything["rows"][:1] and smallest["truncated"] is True


def test_table_read_returns_at_most_a_thousand_rows(client, monkeypatch):
    monkeypatch.setattr(read, "read_data", lambda *_, **__: [{"n": n} for n in range(1500)])
    body = client.get("/api/tables/facts?ticker=MINI", params={"limit": 5000}).json()
    assert len(body["rows"]) == 1000 and body["row_count"] == 1500 and body["truncated"] is True


def test_an_integer_column_filter_from_the_query_string_matches(collected_client):
    body = collected_client.get("/api/tables/income_statement?ticker=MINI", params={"fiscal_year": "2025"}).json()
    assert body["row_count"] > 0 and {row["fiscal_year"] for row in body["rows"]} == {2025}


def test_collect_company_matches_the_mcp_tool(context_mini, client):
    over_http = client.post(f"{COMPANY}/collect").json()
    assert over_http["chosen_breakdowns"] == ["segments"]
    with closing(context_mini.store()) as store:
        store.replace_breakdowns("MINI", "segments", [])
    assert over_http == mcp_call(context_mini, "collect_company", {"ticker": "MINI"})


def test_statement_as_filed_matches_the_mcp_tool(collected_mini, collected_client):
    over_http = collected_client.get(f"{COMPANY}/statements/balance/2025/as-filed").json()
    over_mcp = mcp_call(collected_mini, "read_statement_as_filed",
                        {"ticker": "MINI", "statement": "balance", "fiscal_year": 2025})
    assert over_http == over_mcp and over_http["rows"]


def test_gap_source_lookup_matches_the_mcp_tool(collected_mini, collected_client):
    over_http = collected_client.get(f"{COMPANY}/gap-sources/balance").json()
    over_mcp = mcp_call(collected_mini, "read_gap_sources", {"ticker": "MINI", "group": "balance"})

    assert over_http == over_mcp and over_http["rows"]


def test_propose_mapping_matches_the_mcp_tool(collected_mini, collected_client):
    proposal = {"line_item": "short_term_investments", "expression": "us-gaap:Revenues"}
    over_http = collected_client.post(f"{COMPANY}/mappings", json=proposal).json()
    over_mcp = mcp_call(collected_mini, "propose_mapping", {"ticker": "MINI", **proposal})
    assert over_http == over_mcp and over_http["accepted"] is False


def test_offering_company_tags_over_http_and_mcp_still_saves_private_rules(collected_mini, collected_client):
    proposal = {"line_item": "short_term_investments", "expression": "mini:TreasuryBillsCurrent",
                "company_only": False}
    split = {"ticker": "MINI", "name": "segments", "members": NORTH_SOUTH,
             "fiscal_year_from": 2025, "company_only": False}

    mapping = collected_client.post(f"{COMPANY}/mappings", json=proposal).json()
    breakdown = mcp_call(collected_mini, "propose_breakdown", split)

    assert mapping["accepted"] and breakdown["accepted"]
    for table in ("mappings", "breakdowns"):
        rows = collected_mini.raw_tables.rows(table, "MINI", {})
        assert rows and all(row["company_only"] for row in rows)


def test_a_collector_citation_is_read_back_from_the_company_page(context_mini, mini_sec):
    passage = "No interest expense was incurred in fiscal 2025."
    path = mini_sec / MINI_ACCESSION / "mini-20251231.htm"
    path.write_text(path.read_text().replace("</body>", f"<p>{passage}</p></body>"))
    recheck_statements(context_mini, "MINI")
    with closing(context_mini.store()) as store:
        store.mark_loaded("MINI", context_mini.now())
        report, = store.documents("MINI")
    service = CompanyService(CompanyPorts(context_mini.sec, context_mini.parser, context_mini.storage,
                                          InMemoryJobQueue(), (), context_mini.now))
    client = TestClient(build_app(operations_with(companies=service), allowed_hosts=TEST_HOSTS))

    accepted = mcp_call(context_mini, "resolve_gap", {
        "ticker": "MINI", "line_item": "interest_expense", "fiscal_year": 2025,
        "outcome": "confirmed_zero", "document": report.path, "passage": passage})
    gaps = client.get(COMPANY).json()["gaps"]

    assert accepted["accepted"]
    citation, = gaps["evidence"]
    assert citation["passage"] == passage and citation["value"] == 0
    assert not any(entry["label"] == citation["label"] and 2025 in entry["fiscal_years"]
                   for group in gaps["groups"] for entry in group["entries"])


def test_gap_resolution_requires_a_saved_report_over_http_and_mcp(collected_mini, collected_client):
    claim = {"line_item": "research_development", "fiscal_year": 2025, "outcome": "confirmed_zero",
             "document": DOCUMENT, "passage": PASSAGE}
    write_document(collected_mini)

    refused = collected_client.post(f"{COMPANY}/gap-resolutions", json=claim)
    over_mcp = mcp_call(collected_mini, "resolve_gap", {"ticker": "MINI", **claim})

    assert refused.status_code == 200 and refused.json() == over_mcp
    assert not over_mcp["accepted"] and "annual_report_full" in over_mcp["reason"]


def test_declare_not_reported_is_listed_described_and_answers_like_the_use_case(collected_mini, collected_client):
    document = collected_client.get("/openapi.json").json()
    operation = document["paths"][f"{COMPANY_PATH}/not-reported"]["post"]
    assert "not reported" in operation["description"]
    refused = collected_client.post(f"{COMPANY}/not-reported", json={"line_item": "capex"})
    assert refused.status_code == 200
    over_mcp = mcp_call(collected_mini, "declare_not_reported", {"ticker": "MINI",
                                                                 "line_item": "capex"})
    assert refused.json() == over_mcp and over_mcp["accepted"] is False
    accepted = collected_client.post(f"{COMPANY}/not-reported", json={
        "line_item": "research_development", "fiscal_year_from": 2025})
    assert accepted.json() == {"accepted": True, "reasons": [], "fiscal_years": [2025]}


def test_a_refused_no_breakdown_declaration_lists_every_reason(collected_mini, collected_client):
    refused = collected_client.post(f"{COMPANY}/no-breakdown", json={"name": "segments"})

    assert refused.status_code == 200
    assert refused.json() == mcp_call(collected_mini, "declare_no_breakdown", {"ticker": "MINI", "name": "segments"})
    assert (refused.json()["accepted"], len(refused.json()["reasons"])) == (False, 2)


def test_table_read_matches_the_mcp_tool(collected_mini, collected_client):
    over_http = collected_client.get("/api/tables/income_statement",
                                     params={"ticker": "MINI", "fiscal_year": 2025, "limit": 3, "offset": 1}).json()
    over_mcp = mcp_call(collected_mini, "read_data", {
        "table": "income_statement", "ticker": "MINI", "filters": {"fiscal_year": 2025},
        "limit": 3, "offset": 1})
    assert over_http == over_mcp and over_http["truncated"] is True


def test_price_and_text_figure_match_the_mcp_tools(context_mini, client):
    write_document(context_mini)
    figure = {"name": "revenue", "period": "FY2025", "number_as_written": "1,000", "scale": "millions",
              "unit": "USD", "document": DOCUMENT, "passage": PASSAGE}
    company = {"ticker": "MINI"}
    assert client.post(f"{COMPANY}/price/collect").json() == mcp_call(context_mini, "collect_price", company)
    assert client.post(f"{COMPANY}/text-figures", json=figure).json() == mcp_call(
        context_mini, "record_text_figure", {**company, **figure})


@pytest.mark.parametrize("path, error", [
    ("/api/tables/companies?ticker=../x", "../x is not a valid ticker symbol"),
    ("/api/tables/companies?ticker=ABCDEFGHIJK", "ABCDEFGHIJK is not a valid ticker symbol"),
    ("/api/companies/%2E%2E/statements/income/2025/as-filed", ".. is not a valid ticker symbol"),
])
def test_an_invalid_ticker_in_a_read_is_a_400(context_mini, client, path, error):
    response = client.get(path)
    assert response.status_code == 400 and response.json() == {"error": error}
    assert context_mini.read_store().companies() == []


@pytest.mark.parametrize("ticker, operation, tool", [
    ("ABCDEFGHIJK", "collect", "collect_company"),
    ("%2E%2E", "documents/collect", "collect_documents"),
])
def test_an_invalid_ticker_in_a_collection_is_a_200_failed_receipt_like_the_mcp_tool(
        context_mini, client, ticker, operation, tool):
    response = client.post(f"/api/companies/{ticker}/{operation}")
    assert response.status_code == 200 and response.json()["status"] == "failed"
    over_mcp = mcp_call(context_mini, tool, {"ticker": ticker.replace("%2E", ".")})
    assert response.json() == over_mcp
    assert context_mini.read_store().companies() == []


def test_an_invalid_ticker_in_a_proposal_is_a_200_refusal(context_mini, client):
    response = client.post("/api/companies/ABCDEFGHIJK/mappings", json={
        "line_item": "short_term_investments", "expression": "us-gaap:Revenues"})
    assert response.status_code == 200
    assert response.json() == {"accepted": False, "reasons": ["ABCDEFGHIJK is not a valid ticker symbol"],
                               "values": {}, "labels": {}}


def test_a_slash_in_a_ticker_never_reaches_the_use_case(context_mini, client):
    assert client.post("/api/companies/..%2Fx/collect").status_code == 404
    assert context_mini.read_store().companies() == []


def test_an_unknown_filter_column_is_a_400(collected_client):
    response = collected_client.get("/api/tables/income_statement?ticker=MINI", params={"colour": "red"})
    assert response.status_code == 400 and response.json() == {"error": "income_statement has no column colour"}


def test_an_invalid_statement_is_a_400(collected_client):
    response = collected_client.get(f"{COMPANY}/statements/equity/2025/as-filed")
    assert response.status_code == 400 and response.json()["error"].startswith("equity is not a statement")


def test_an_unknown_table_is_a_404_before_and_after_a_collection(collected_client, client):
    after = collected_client.get("/api/tables/nope?ticker=MINI")
    assert after.status_code == 404
    assert after.json()["error"].startswith("nope is not a table; use one of companies")
    before = client.get("/api/tables/nope?ticker=ZZZZ")
    assert before.status_code == 404 and before.json() == after.json()


def test_a_missing_body_field_is_a_422(collected_client):
    response = collected_client.post(f"{COMPANY}/mappings", json={"line_item": "short_term_investments"})
    assert response.status_code == 422


def test_an_unexpected_failure_is_a_500_and_is_logged(client, monkeypatch, caplog):
    def broken(*_, **__):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(prices, "collect_price", broken)
    with caplog.at_level(logging.ERROR):
        response = client.post(f"{COMPANY}/price/collect")
    assert response.status_code == 500
    assert response.json() == {"error": "internal error: RuntimeError: disk on fire"}
    assert any(record.exc_info for record in caplog.records)


def served_under(base_path):
    operations = operations_with()
    app = build_app(operations, tool_endpoint=tool_endpoint(operations), base_path=base_path)
    return TestClient(app, base_url="http://localhost")


@pytest.mark.parametrize("base_path", ["/investing-research", ""])
def test_every_route_answers_under_the_base_path(base_path):
    with served_under(base_path) as served:
        document = served.get(f"{base_path}/openapi.json").json()
        routes = {(method, path) for path, operations in document["paths"].items() for method in operations}
        assert routes == {(method, f"{base_path}{path}") for method, path in ROUTES}
        assert served.get(f"{base_path}/api/health").json() == {"status": "ok"}
        for page in ("/docs", "/redoc"):
            response = served.get(f"{base_path}{page}")
            assert response.status_code == 200 and f"{base_path}/openapi.json" in response.text
        assert served.get(f"{base_path}/docs/oauth2-redirect").status_code == 200
        listed = served.post(f"{base_path}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
                             headers={"Accept": "application/json, text/event-stream"}, follow_redirects=False)
        assert listed.status_code == 200 and listed.json()["result"]["tools"]


def test_nothing_answers_outside_the_base_path():
    with served_under("/investing-research") as served:
        for path in ("/api/health", "/api/companies", "/openapi.json", "/docs", "/redoc", "/docs/oauth2-redirect", "/mcp"):
            assert served.get(path).status_code == 404, path


def test_an_empty_base_path_leaves_every_route_where_it_was():
    operations = operations_with()
    assert [route.path for route in build_app(operations).router.routes if hasattr(route, "path")] == [
        route.path for route in build_app(operations, base_path="").router.routes if hasattr(route, "path")]
    with TestClient(build_app(operations), base_url="http://localhost") as served:
        assert served.get("/api/health").status_code == 200 and served.get("/openapi.json").status_code == 200


def test_the_openapi_document_lists_every_route_and_describes_every_body_field(client):
    document = client.get("/openapi.json").json()
    routes = {(method, path) for path, operations in document["paths"].items() for method in operations}
    assert routes == ROUTES
    for path, operations in document["paths"].items():
        for method, operation in operations.items():
            assert operation.get("summary", "").strip(), f"{method} {path}"
    requests = [operation["requestBody"] for operations in document["paths"].values()
                for operation in operations.values() if "requestBody" in operation]
    schemas = [request["content"]["application/json"]["schema"] for request in requests]
    bodies = [schema["$ref"].rsplit("/", 1)[1] for schema in schemas if "$ref" in schema]
    assert len(bodies) == 27
    plain_objects = [schema for schema in schemas if "$ref" not in schema]
    assert len(plain_objects) == 2 and all(schema["description"].strip() for schema in plain_objects)
    for body in bodies:
        for field, schema in document["components"]["schemas"][body]["properties"].items():
            assert schema.get("description", "").strip(), f"{body}.{field}"
    statement = next(operation for path, operations in document["paths"].items() if "as-filed" in path
                     for operation in operations.values())
    assert "concept" in statement["description"]


def run_mode_and_report_loaded(mode, module):
    script = (f"import sys; from solidus.app.__main__ import main; code = main([{mode!r}]); "
              f"print(code, {module!r} in sys.modules)")
    environment = {**os.environ, "SR_SEC_USER_AGENT": PLACEHOLDER_USER_AGENT}
    finished = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True,
                              env=environment)
    return finished.stdout.strip()


def test_api_mode_loads_the_tool_package():
    assert run_mode_and_report_loaded("api", "solidus.interfaces.mcp") == "2 True"


def test_api_mode_loads_fastapi():
    assert run_mode_and_report_loaded("api", "fastapi") == "2 True"


def test_api_mode_serves_the_tools(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "RESEARCH_AGENT_AUTH", "APP_BASE_PATH"):
        monkeypatch.delenv(name, raising=False)
    served_apps = []
    monkeypatch.setattr("solidus.app.__main__.build_operations", operations_with)
    monkeypatch.setattr("solidus.app.__main__.build_run_scope", RecordingRunScope)
    monkeypatch.setattr("solidus.app.__main__.migrate_database", list)
    monkeypatch.setattr("uvicorn.run", lambda app, **options: served_apps.append(app))
    assert main(["api"]) == 0
    [app] = served_apps
    with TestClient(app, base_url="http://localhost") as served:
        response = served.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
                               headers={"Accept": "application/json, text/event-stream"})
    assert response.status_code == 200 and response.json()["result"]["tools"]


def test_api_mode_refuses_to_start_without_a_real_user_agent(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", PLACEHOLDER_USER_AGENT)
    assert main(["api"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "SR_SEC_USER_AGENT" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_api_mode_refuses_to_start_without_a_database_address(monkeypatch, capsys):
    def served(*arguments, **options):
        raise AssertionError("served without RESEARCH_DATABASE_URL")

    monkeypatch.setattr("uvicorn.run", served)
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.delenv("RESEARCH_DATABASE_URL", raising=False)
    assert main(["api"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "RESEARCH_DATABASE_URL" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_the_default_hosts_are_localhost_only(context_mini):
    local = TestClient(build_app(operations_with(collection=ContextOperations(context_mini))), base_url="http://localhost:8321")
    assert local.get("/api/health").json() == {"status": "ok"}
    assert TestClient(build_app(operations_with(collection=ContextOperations(context_mini))), base_url="http://127.0.0.1:8321").get("/api/health").status_code == 200
    assert TestClient(build_app(operations_with(collection=ContextOperations(context_mini)))).get("/api/health").status_code == 400


def test_a_request_for_another_host_is_a_400(client):
    response = client.get("/api/health", headers={"Host": "evil.example"})
    assert response.status_code == 400 and response.json() == {"error": "this service does not answer on this host"}
    assert client.get("/api/tables/companies?ticker=MINI", headers={"Host": "evil.example:8321"}).status_code == 400


def test_a_host_not_allowed_is_refused():
    app = build_app(operations_with(), allowed_hosts=("localhost", "test.example", "api"))
    response = TestClient(app, base_url="http://other.example").get("/api/health")
    assert response.status_code == 400 and response.json() == {"error": "this service does not answer on this host"}


@pytest.mark.parametrize("host", ["test.example", "TEST.Example:443", "api:8321"])
def test_a_configured_host_is_answered(monkeypatch, host):
    monkeypatch.setenv("RESEARCH_ALLOWED_HOSTS", " Test.Example , api,")
    app = build_app(operations_with(), config.allowed_hosts())
    assert TestClient(app).get("/api/health", headers={"Host": host}).status_code == 200
    origin = TestClient(app, base_url="http://localhost").get("/api/health", headers={"Origin": f"https://{host}"})
    assert origin.status_code == 200


def test_a_request_from_another_website_is_a_403_and_collects_nothing(context_mini, client):
    response = client.post(f"{COMPANY}/collect", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert response.json() == {"error": "requests from other websites are not accepted"}
    assert client.get("/api/health", headers={"Origin": "null"}).status_code == 403
    assert context_mini.read_store().companies() == []


def test_a_request_from_a_local_page_is_accepted(client):
    response = client.post(f"{COMPANY}/collect", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200 and response.json()["status"] == "complete_with_gaps"


def test_a_request_without_an_origin_is_accepted(client):
    response = client.post(f"{COMPANY}/price/collect")
    assert response.status_code == 200 and response.json()["status"] == "complete"


def test_compose_publishes_the_port_on_loopback_only():
    assert re.findall(r'ports: \["([^"]*)"\]', COMPOSE.read_text(encoding="utf-8")) == [
        "127.0.0.1:${RESEARCH_API_PORT:-8321}:8321", "127.0.0.1:${RESEARCH_POSTGRES_PORT:-5432}:5432"]


def test_compose_listens_on_every_container_interface():
    assert re.search(r"^\s*RESEARCH_API_HOST: 0\.0\.0\.0$", COMPOSE.read_text(encoding="utf-8"), re.MULTILINE)


def test_an_unparseable_host_is_a_400(client):
    response = client.get("/api/health", headers={"Host": "["})
    assert response.status_code == 400 and response.json() == {"error": "this service does not answer on this host"}


def test_an_unparseable_origin_is_a_403(client):
    response = client.get("/api/health", headers={"Origin": "http://["})
    assert response.status_code == 403 and response.json() == {"error": "requests from other websites are not accepted"}


@pytest.mark.parametrize("query, name", [
    ("fiscal_year=2025&fiscal_year=2024", "fiscal_year"),
    ("limit=2&limit=5", "limit"),
    ("ticker=MINI&ticker=PEER", "ticker"),
])
def test_a_repeated_query_parameter_is_a_400(collected_client, query, name):
    response = collected_client.get(f"/api/tables/income_statement?{query}")
    assert response.status_code == 400 and response.json() == {"error": f"{name} is given more than once"}


def test_health_is_answered_without_a_thread(client):
    health = next(route.endpoint for route in client.app.routes if getattr(route, "path", None) == "/api/health")
    assert inspect.iscoroutinefunction(health)
    assert client.get("/api/health").json() == {"status": "ok"}







def test_a_breakdown_is_proposed_and_matches_the_mcp_tool(collected_mini, collected_client):
    proposal = {"name": "segments", "members": NORTH_SOUTH, "fiscal_year_from": 2025}
    response = collected_client.post(f"{COMPANY}/breakdowns", json=proposal)
    assert response.status_code == 200
    assert response.json() == {"accepted": True, "reasons": [], "values": {"2025": {"North": 700.0, "South": 300.0}},
                               "labels": {"North": "North", "South": "South"}}
    assert response.json() == mcp_call(collected_mini, "propose_breakdown",
                                       {"ticker": "MINI", **proposal})


@pytest.mark.parametrize("members, reason", [
    ([{"name": "North", "tags": "mini:NorthMember"}], "North's tags must be a list of text, not one piece of text"),
    (["North"], "member 1 must be an object with a name and a list of tags"),
    ("North", "members must be a list of objects, each with a name and a list of tags"),
])
def test_a_member_of_the_wrong_shape_is_a_200_refusal_with_a_sentence(collected_client, members, reason):
    response = collected_client.post(f"{COMPANY}/breakdowns", json={"name": "segments", "members": members})
    assert response.status_code == 200
    assert response.json() == {"accepted": False, "reasons": [reason], "values": {}, "labels": {}}


def test_a_report_table_is_read_and_matches_the_mcp_tool(collected_mini, collected_client):
    response = collected_client.get("/api/companies/MINI/report-tables/income_statement")
    assert response.status_code == 200
    assert response.json()["markdown"].startswith("**Income statement (")
    assert response.json() == mcp_call(collected_mini, "read_table", {"company": "MINI", "table": "income_statement"})


def test_a_report_table_takes_its_argument_from_the_query(collected_mini, collected_client):
    quarters = read.read_data(collected_mini, table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")
    response = collected_client.get("/api/companies/MINI/report-tables/quarter_results",
                                    params={"argument": f"FY{year}Q{number}"})
    assert response.status_code == 200
    assert response.json() == mcp_call(collected_mini, "read_table", {
        "company": "MINI", "table": f"quarter_results FY{year}Q{number}"})


@pytest.mark.parametrize("path, error", [
    ("/api/companies/MINI/report-tables/nonsense", "nonsense is not a report table; use one of income_statement"),
    ("/api/companies/MINI/report-tables/quarter_results", "quarter_results needs a quarter"),
    ("/api/companies/MINI/report-tables/income_statement?argument=FY2025", "income_statement takes no argument"),
])
def test_a_report_table_that_cannot_be_built_is_a_400(collected_client, path, error):
    response = collected_client.get(path)
    assert response.status_code == 400 and response.json()["error"].startswith(error)


def test_a_web_document_is_saved_and_matches_the_mcp_tool(collected_mini, collected_client):
    collected_mini.web.pages[WEB_ADDRESS] = WebPage(WEB_ADDRESS, "text/html", CALL.encode())
    page = {"url": WEB_ADDRESS, "name": "q4-2025-call"}
    response = collected_client.post(f"{COMPANY}/web-documents", json=page)
    assert response.status_code == 200
    assert response.json() == {"saved": True, "reason": None,
                               "path": "MINI/web/q4-2025-call.md", "words": 100}
    assert response.json() == mcp_call(collected_mini, "save_web_document", {"ticker": "MINI",
                                                                           **page})


def test_a_web_document_that_cannot_be_fetched_is_a_200_refusal(collected_client):
    response = collected_client.post(f"{COMPANY}/web-documents", json={"url": "https://investor.mini.example.com/gone",
                                                              "name": "gone"})
    assert response.status_code == 200
    assert response.json() == {"saved": False, "reason": "the site answered 404", "path": None, "words": 0}


BUSY = "another operation is writing to this database; try again shortly"
STUB_COMPANY = {"ticker": "MINI"}
STUB_FIGURE = {"name": "revenue", "period": "FY2025", "number_as_written": "1,000", "scale": "millions",
               "unit": "USD", "document": DOCUMENT, "passage": PASSAGE}
STUB_RESOLVE = {"company": "MINI", "source": "breakdown", "name": "segments/Europe, Middle East and Africa",
                "period_type": "FY"}
STUB_SECTION = {"key": "business", "body": "Sells shoes."}
STUB_VERDICT = {"business_fundamentals": "passes", "management": "fails", "body": "Ten answers."}
STUB_JUDGMENT = {"target": "panel:7", "level": "fine", "text": "Steady.",
                 "sources": [{"kind": "table", "ref": "balance_sheet", "note": ""}]}
STUB_NODES = [{"name": "revenue", "label": "Revenue", "unit": "USD"}]
STUB_ENTRIES = [{"node": "revenue", "fiscal_year": 2027, "value": 1.0}]
STUB_ROUTES = [
    ("post", f"{COMPANY}/collect", {}, "collect_company", STUB_COMPANY),
    ("post", f"{COMPANY}/documents/collect", {}, "collect_documents", STUB_COMPANY),
    ("post", f"{COMPANY}/price/collect", {}, "collect_price", STUB_COMPANY),
    ("get", f"{COMPANY}/statements/income/2025/as-filed", {}, "read_statement_as_filed",
     {**STUB_COMPANY, "statement": "income", "fiscal_year": 2025}),
    ("get", f"{COMPANY}/gap-sources/balance?offset=5", {}, "read_gap_sources",
     {**STUB_COMPANY, "group": "balance", "offset": 5}),
    ("post", f"{COMPANY}/mappings",
     {"json": {"line_item": "revenue", "expression": "us-gaap:Revenues", "fiscal_year_from": 2020}},
     "propose_mapping", {**STUB_COMPANY, "line_item": "revenue", "expression": "us-gaap:Revenues",
                         "fiscal_year_from": 2020, "fiscal_year_to": None, "company_only": True}),
    ("post", f"{COMPANY}/not-reported", {"json": {"line_item": "revenue", "fiscal_year_to": 2022}},
     "declare_not_reported", {**STUB_COMPANY, "line_item": "revenue", "fiscal_year_from": None,
                              "fiscal_year_to": 2022}),
    ("post", f"{COMPANY}/no-breakdown", {"json": {"name": "channels"}}, "declare_no_breakdown",
     {**STUB_COMPANY, "name": "channels"}),
    ("post", f"{COMPANY}/text-figures", {"json": STUB_FIGURE}, "record_text_figure",
     {**STUB_COMPANY, **STUB_FIGURE, "scale_passage": None}),
    ("get", "/api/tables/income_statement",
     {"params": {"ticker": "MINI", "fiscal_year": "2025", "limit": 3, "offset": 1}}, "read_data",
     {"table": "income_statement", "ticker": "MINI", "filters": {"fiscal_year": "2025"},
      "limit": 3, "offset": 1}),
    ("get", "/api/tables/income_statement", {}, "read_data",
     {"table": "income_statement", "ticker": None, "filters": {}, "limit": DEFAULT_ROWS,
      "offset": 0}),
    ("post", f"{COMPANY}/breakdowns",
     {"json": {"name": "region", "members": NORTH_SOUTH, "fiscal_year_from": 2021}}, "propose_breakdown",
     {**STUB_COMPANY, "name": "region", "members": NORTH_SOUTH, "fiscal_year_from": 2021, "fiscal_year_to": None, "company_only": True}),
    ("get", "/api/companies/MINI/report-tables/quarter_results", {"params": {"argument": "FY2026Q2"}}, "read_table",
     {"company": "MINI", "table": "quarter_results FY2026Q2"}),
    ("get", "/api/companies/MINI/report-tables/income_statement", {}, "read_table",
     {"company": "MINI", "table": "income_statement"}),
    ("post", f"{COMPANY}/web-documents", {"json": {"url": WEB_ADDRESS, "name": "call"}}, "save_web_document",
     {**STUB_COMPANY, "url": WEB_ADDRESS, "name": "call"}),
    ("get", "/api/companies", {}, "list_companies", {}),
    ("get", "/api/companies/search", {"params": {"query": "mini"}}, "search_companies", {"query": "mini"}),
    ("get", "/api/companies/search", {}, "search_companies", {"query": ""}),
    ("post", f"{COMPANY}/load", {}, "request_load", STUB_COMPANY),
    ("post", f"{COMPANY}/refresh", {}, "request_refresh", STUB_COMPANY),
    ("get", COMPANY, {}, "open_company", STUB_COMPANY),
    ("put", f"{COMPANY}/favourite", {"json": {"favourite": True}}, "set_favourite",
     {**STUB_COMPANY, "favourite": True}),
    ("put", f"{COMPANY}/peers/PEER", {}, "add_peer", {**STUB_COMPANY, "peer": "PEER"}),
    ("delete", f"{COMPANY}/peers/PEER", {}, "remove_peer", {**STUB_COMPANY, "peer": "PEER"}),
    ("get", "/api/jobs/7", {}, "job", {"job_id": 7}),
    ("get", f"{COMPANY}/figures", {}, "list_figures", STUB_COMPANY),
    ("post", "/api/figures/resolve", {"json": STUB_RESOLVE}, "resolve_figure", STUB_RESOLVE),
    ("get", f"{COMPANY}/figures/explain", {"params": {"source": "metric", "name": "roic_pct"}}, "explain_figure",
     {**STUB_COMPANY, "source": "metric", "name": "roic_pct", "period_type": "FY"}),
    ("get", "/api/explanations", {"params": {"kind": "status"}}, "list_explanations",
     {"kind": "status", "limit": DEFAULT_ENTRIES, "offset": 0}),
    ("put", f"{COMPANY}/sections", {"json": STUB_SECTION}, "save_section", {"company": "MINI", **STUB_SECTION}),
    ("put", f"{COMPANY}/judgments", {"json": STUB_JUDGMENT}, "save_judgment", {"company": "MINI", **STUB_JUDGMENT}),
    ("post", f"{COMPANY}/judgments/confirm", {"json": {"target": "panel:7"}}, "confirm_judgment",
     {"company": "MINI", "target": "panel:7"}),
    ("get", f"{COMPANY}/research", {}, "read_research",
     {"company": "MINI", "include_text": False, "limit": 50, "offset": 0}),
    ("get", f"{COMPANY}/research", {"params": {"include_text": True, "limit": 3, "offset": 2}}, "read_research",
     {"company": "MINI", "include_text": True, "limit": 3, "offset": 2}),
    ("get", f"{COMPANY}/research/item", {"params": {"item": "section:business"}}, "read_research_item",
     {"company": "MINI", "item": "section:business"}),
    ("put", f"{COMPANY}/verdict", {"json": STUB_VERDICT}, "save_verdict", {"company": "MINI", **STUB_VERDICT}),
    ("get", f"{COMPANY}/verdict", {}, "read_verdict", {"company": "MINI"}),
    ("get", f"{COMPANY}/documents", {"params": {"kind": "web", "limit": 3, "offset": 2}}, "list_documents",
     {"company": "MINI", "kind": "web", "limit": 3, "offset": 2}),
    ("get", f"{COMPANY}/documents/search", {"params": {"query": "debt", "path": "MINI/a.md"}}, "search_documents",
     {"company": "MINI", "query": "debt", "kind": None, "path": "MINI/a.md", "limit": 20, "offset": 0}),
    ("get", f"{COMPANY}/documents/view", {"params": {"path": "MINI/a.md"}},
     "view_document", {"company": "MINI", "path": "MINI/a.md"}),
    ("get", f"{COMPANY}/documents/lines", {"params": {"path": "MINI/a.md", "from_line": 3, "to_line": 9}},
     "read_document", {"company": "MINI", "path": "MINI/a.md", "from_line": 3, "to_line": 9}),
    ("put", f"{COMPANY}/projection", {"json": {"nodes": STUB_NODES}}, "save_projection_tree",
     {"company": "MINI", "nodes": STUB_NODES, "base_fiscal_year": None, "values": None}),
    ("put", f"{COMPANY}/projection/cases/base/values", {"json": {"values": STUB_ENTRIES}}, "set_projection_values",
     {"company": "MINI", "case": "base", "values": STUB_ENTRIES}),
    ("put", f"{COMPANY}/projection/reasoning", {"json": {"lens": "value", "basis": {"revenue": "Units grow."}}},
     "set_projection_reasoning",
     {"company": "MINI", "lens": "value", "rationale": None, "basis": {"revenue": "Units grow."}}),
    ("post", f"{COMPANY}/projection/settle", {}, "settle_projection", {"company": "MINI"}),
    ("get", f"{COMPANY}/projection", {}, "read_projection", {"company": "MINI"}),
    ("get", f"{COMPANY}/projection/tracking", {}, "read_projection_tracking", {"company": "MINI"}),
    ("get", "/api/projections", {}, "list_projections",
     {"query": None, "case": None, "status": None, "min_return_pct": None, "limit": 50, "offset": 0}),
    ("get", "/api/projections",
     {"params": {"query": "mini", "case": "bull", "status": "behind", "min_return_pct": 8, "limit": 1, "offset": 2}},
     "list_projections",
     {"query": "mini", "case": "bull", "status": "behind", "min_return_pct": 8.0, "limit": 1, "offset": 2}),
]
@pytest.fixture
def operations():
    return RecordingOperations()


@pytest.fixture
def stub_client(operations):
    return TestClient(build_app(operations_with(collection=operations, companies=operations, figures=operations,
                                                explanations=operations, research=operations, documents=operations,
                                                projections=operations),
                                allowed_hosts=TEST_HOSTS))


@pytest.mark.parametrize("method, path, options, operation, arguments", STUB_ROUTES)
def test_every_route_passes_its_arguments_to_the_operation(
        stub_client, operations, method, path, options, operation, arguments):
    response = getattr(stub_client, method)(path, **options)
    assert response.status_code == 200
    assert operations.calls == [(operation, arguments)]


def test_the_answer_of_a_statement_read_is_wrapped_as_rows(stub_client):
    assert stub_client.get(f"{COMPANY}/statements/income/2025/as-filed").json() == {
        "rows": [{"row": "read_statement_as_filed"}]}


def test_the_answer_of_an_operation_is_the_response_body(stub_client):
    assert stub_client.post(f"{COMPANY}/collect").json() == {"operation": "collect_company"}


@pytest.mark.parametrize("error, status, body", [
    (UnknownTable("nope is not a table"), 404, {"error": "nope is not a table"}),
    (DatabaseBusy(), 503, {"error": BUSY}),
    (ValueError("that is not valid"), 400, {"error": "that is not valid"}),
    (NotFound("COST is not loaded"), 404, {"error": "COST is not loaded"}),
    (UnknownFigure("ZZZZ is not loaded"), 404, {"error": "ZZZZ is not loaded"}),
    (LoadRefused("TSM files no US GAAP annual report"), 422, {"error": "TSM files no US GAAP annual report"}),
    (SecUnavailable(503, "https://data.sec.gov/x"), 503, {"error": str(SecUnavailable(503, "https://data.sec.gov/x"))}),
    (ItemRefused(["a is wrong", "b is wrong"]), 422,
     {"error": "a is wrong; b is wrong", "reasons": ["a is wrong", "b is wrong"]}),
    (DocumentRefused(["a is wrong", "b is wrong"]), 422,
     {"error": "a is wrong; b is wrong", "reasons": ["a is wrong", "b is wrong"]}),
    (RuntimeError("disk on fire"), 500, {"error": "internal error: RuntimeError: disk on fire"}),
    (NoProjection("MINI has no projection"), 404, {"error": "MINI has no projection"}),
    (ProjectionRefused(["one", "two"]), 422, {"error": "one; two", "reasons": ["one", "two"]}),
])
@pytest.mark.parametrize("method, path, options, operation, arguments", STUB_ROUTES)
def test_every_error_class_has_its_response(
        stub_client, operations, method, path, options, operation, arguments, error, status, body):
    operations.failure = error
    response = getattr(stub_client, method)(path, **options)
    assert (response.status_code, response.json()) == (status, body)


def test_a_refused_projection_answers_422_with_every_reason(stub_client, operations):
    operations.failure = ProjectionRefused(["no price", "no revenue"])

    response = stub_client.get(f"{COMPANY}/projection")

    assert (response.status_code, response.json()) == (
        422, {"error": "no price; no revenue", "reasons": ["no price", "no revenue"]})


def test_two_calls_run_side_by_side(stub_client, operations):
    both_inside = threading.Barrier(2, timeout=5)
    operations.while_running = lambda operation: both_inside.wait()
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: stub_client.post(f"{COMPANY}/collect"), range(2)))
    assert [response.status_code for response in responses] == [200, 200]


@pytest.fixture
def company_world(mini_sec):
    storage = InMemoryStorage()
    ports = CompanyPorts(FakeSecSource(mini_sec), SecParser(), storage, InMemoryJobQueue(), (),
                         lambda: datetime(2026, 12, 5, 12, 0, tzinfo=UTC))
    return TestClient(build_app(operations_with(companies=CompanyService(ports)), allowed_hosts=TEST_HOSTS)), mini_sec


JOB_FIELDS = ["id", "kind", "company", "status", "progress", "error", "created_at", "started_at", "finished_at"]


def test_a_load_request_answers_with_a_job(company_world):
    client, _ = company_world
    response = client.post(f"{COMPANY}/load")
    assert response.status_code == 200
    body = response.json()
    assert list(body) == JOB_FIELDS
    assert (body["kind"], body["status"], body["company"]) == ("load_company", "queued", "MINI")


def test_the_job_is_read_back_by_its_id(company_world):
    client, _ = company_world
    job = client.post(f"{COMPANY}/load").json()
    assert client.get(f"/api/jobs/{job['id']}").json() == job


def test_an_unknown_job_is_a_404(company_world):
    client, _ = company_world
    response = client.get("/api/jobs/99")
    assert (response.status_code, response.json()) == (404, {"error": "no job 99"})


def test_a_job_id_that_is_not_a_number_is_a_422(company_world):
    client, _ = company_world
    assert client.get("/api/jobs/abc").status_code == 422


def test_a_company_with_no_annual_report_is_a_422(company_world):
    client, folder = company_world
    submissions = json.loads((folder / "submissions.json").read_text())
    submissions["filings"]["recent"]["form"] = ["8-K" for _ in submissions["filings"]["recent"]["form"]]
    (folder / "submissions.json").write_text(json.dumps(submissions))
    response = client.post(f"{COMPANY}/load")
    assert (response.status_code, response.json()) == (422, {"error": "MINI files no US GAAP annual report"})


def test_an_unlisted_ticker_is_a_404(company_world):
    client, _ = company_world
    response = client.post("/api/companies/ZZZZ/load")
    assert (response.status_code, response.json()) == (404, {"error": "ZZZZ is not a ticker the SEC lists"})


def test_the_sec_being_unreachable_is_a_503(company_world):
    client, folder = company_world
    (folder / "company_tickers.json").unlink()
    response = client.post(f"{COMPANY}/load")
    assert response.status_code == 503 and response.json()["error"]


def test_a_favourite_that_is_not_a_boolean_is_a_422(company_world):
    client, _ = company_world
    client.post(f"{COMPANY}/load")
    response = client.put(f"{COMPANY}/favourite", json={"favourite": "yes"})
    assert response.status_code == 422
    assert client.get(COMPANY).json()["favourite"] is False


def test_the_list_and_the_search_answer_bare_lists(company_world):
    client, _ = company_world
    client.post(f"{COMPANY}/load")
    listed = client.get("/api/companies").json()
    assert isinstance(listed, list) and [entry["ticker"] for entry in listed] == ["MINI"]
    found = client.get("/api/companies/search", params={"query": "mini"}).json()
    assert isinstance(found, list) and [match["ticker"] for match in found] == ["MINI"]


def test_search_is_not_read_as_a_ticker(company_world):
    client, _ = company_world
    client.post(f"{COMPANY}/load")
    found = client.get("/api/companies/search?query=mini").json()
    assert [match["ticker"] for match in found] == ["MINI"]
    assert client.get("/api/companies/MINI").json()["ticker"] == "MINI"


def test_a_peer_is_added_and_removed(company_world):
    client, folder = company_world
    client.post(f"{COMPANY}/load")
    tickers = json.loads((folder / "company_tickers.json").read_text())
    tickers["9"] = {"cik_str": 9, "ticker": "PEER", "title": "Peer Inc"}
    (folder / "company_tickers.json").write_text(json.dumps(tickers))
    added = client.put(f"{COMPANY}/peers/PEER").json()
    assert list(added) == ["ticker", "peer", "linked", "job"]
    assert (added["ticker"], added["peer"], added["linked"]) == ("MINI", "PEER", True)
    removed = client.delete(f"{COMPANY}/peers/PEER").json()
    assert removed == {"ticker": "MINI", "peer": "PEER", "linked": False}


FIGURES_AT = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
MEMBER = "Europe, Middle East and Africa"


@pytest.fixture
def figure_client():
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), FIGURES_AT)
        store.upsert_company(Company("IDLE", "0000000003", "Idle Inc", "1231"), FIGURES_AT)
        store.replace_values("MINI", [LineItemValue("revenue", "FY", 2025, None, date(2025, 12, 31),
                                                    1000.0, "resolved", None, "")])
        store.replace_breakdown_figures("MINI", [BreakdownFigure("segments", MEMBER, 0, 2025,
                                                                date(2025, 12, 31), 600.0, None, None)])
    operations = operations_with(figures=FigureService(storage, store_figure_sources))
    return TestClient(build_app(operations, allowed_hosts=TEST_HOSTS))


def resolve_request(**changes):
    return {"company": "MINI", "source": "line_item", "name": "revenue", "period_type": "FY", **changes}


def test_the_figures_of_a_company_are_a_bare_list(figure_client):
    response = figure_client.get(f"{COMPANY}/figures")
    assert response.status_code == 200
    assert isinstance(response.json(), list) and response.json()
    assert all(set(entry) == {"address", "label", "unit"} for entry in response.json())


def test_a_figure_is_resolved_with_its_points(figure_client):
    response = figure_client.post("/api/figures/resolve", json=resolve_request())
    assert response.status_code == 200
    assert response.json() == {
        "address": resolve_request(), "label": "Revenue", "unit": "USD",
        "points": [{"fiscal_year": 2025, "fiscal_quarter": None, "period_end": "2025-12-31",
                    "value": 1000.0, "status": "resolved"}]}


def test_a_breakdown_member_with_slashes_and_commas_is_resolved(figure_client):
    response = figure_client.post("/api/figures/resolve",
                                  json=resolve_request(source="breakdown", name=f"segments/{MEMBER}"))
    assert response.status_code == 200
    assert response.json()["label"] == MEMBER
    assert [point["value"] for point in response.json()["points"]] == [600.0]


@pytest.mark.parametrize("changes, error", [
    ({"company": "ZZZZ"}, "ZZZZ is not loaded"),
    ({"source": "nonsense"},
     "nonsense is not a figure source; use one of line_item, metric, breakdown, text_figure"),
    ({"name": "revenu"}, "MINI has no line_item figure named revenu with period type FY"),
])
def test_an_unknown_company_source_and_name_are_each_a_404(figure_client, changes, error):
    response = figure_client.post("/api/figures/resolve", json=resolve_request(**changes))
    assert (response.status_code, response.json()) == (404, {"error": error})


@pytest.mark.parametrize("period_type", ["M", "fy"])
def test_a_period_type_that_is_not_one_is_a_400(figure_client, period_type):
    response = figure_client.post("/api/figures/resolve", json=resolve_request(period_type=period_type))
    assert (response.status_code, response.json()) == (400, {"error": "period_type must be one of FY, Q, TTM"})


def test_a_resolve_without_a_name_is_a_422(figure_client):
    body = resolve_request()
    del body["name"]
    assert figure_client.post("/api/figures/resolve", json=body).status_code == 422


def test_a_name_that_is_not_text_is_a_422(figure_client):
    assert figure_client.post("/api/figures/resolve", json=resolve_request(name=5)).status_code == 422


def test_a_text_that_is_not_a_ticker_is_a_400(figure_client):
    assert figure_client.get("/api/companies/not%20a%20ticker/figures").status_code == 400


def test_a_company_known_and_not_loaded_lists_nothing(figure_client):
    response = figure_client.get("/api/companies/IDLE/figures")
    assert (response.status_code, response.json()) == (200, [])


def _declared_answers(client) -> dict:
    document = client.get("/openapi.json").json()
    declared = {}
    for methods in document["paths"].values():
        for operation in methods.values():
            schema = operation["responses"]["200"].get("content", {}).get("application/json", {}).get("schema", {})
            name = schema.get("items", schema).get("$ref", "").rsplit("/", 1)[-1]
            declared[operation["operationId"].split("_api_")[0]] = (schema.get("type"), name)
    return declared


def test_each_company_route_declares_its_answer(stub_client):
    declared = _declared_answers(stub_client)

    assert {name: declared[name] for name in (
        "list_companies", "search_companies", "request_load", "request_refresh", "open_company", "set_favourite",
        "add_peer", "remove_peer", "job")} == {
        "list_companies": ("array", "CompanyEntry"), "search_companies": ("array", "SearchMatch"),
        "request_load": (None, "JobAnswer"), "request_refresh": (None, "JobAnswer"),
        "open_company": (None, "CompanyStatus"), "set_favourite": (None, "FavouriteAnswer"),
        "add_peer": (None, "PeerAnswer"), "remove_peer": (None, "PeerAnswer"), "job": (None, "JobAnswer"),
    }


def test_the_declared_company_answers_keep_every_field_the_service_returns(mini_sec):
    storage, now = InMemoryStorage(), datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
    service = CompanyService(CompanyPorts(
        FakeSecSource(mini_sec), SecParser(), storage, InMemoryJobQueue(), (), lambda: now))
    client = TestClient(build_app(operations_with(companies=service), allowed_hosts=TEST_HOSTS))
    with closing(storage.open()) as store:
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), now)
        store.mark_loaded("MINI", now)
        store.register_company(Company("PEER", "0000000003", "Peer Inc", "1231"))
        store.replace_values("MINI", [
            LineItemValue("revenue", "FY", 2025, None, date(2025, 12, 31), 1000.0, "resolved", None, ""),
            LineItemValue("capex", "FY", 2025, None, date(2025, 12, 31), None, "unmapped", None, "")])
    client.post(f"{COMPANY}/refresh")

    assert client.get("/api/companies").json() == service.list_companies()
    assert client.get(COMPANY).json() == service.open_company(ticker="MINI")
    added = client.put(f"{COMPANY}/peers/PEER").json()
    assert added == service.add_peer(ticker="MINI", peer="PEER") and added["job"]["company"] == "PEER"

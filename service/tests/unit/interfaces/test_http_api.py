import inspect
import logging
import os
import re
import subprocess
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anyio
import pytest
from fastapi.testclient import TestClient
from mcp import Client

from database_states import a_writer_holding_the_lock
from fakes import RecordingOperations
from research_data.__main__ import main
from research_data.config import PLACEHOLDER_USER_AGENT
from research_data.interfaces.http.app import build_app
from research_data.interfaces.mcp.server import build_server
from research_data.interfaces.serial import use_case_lock
from research_data.store.sqlite_store import SCHEMA_VERSION
from research_data.usecases import prices, read
from research_data.usecases.projections import ASSUMPTION_NAMES
from research_data.usecases.context_operations import ContextOperations
from research_data.usecases.operations import DEFAULT_ROWS
from research_data.usecases.errors import DatabaseBusy, SchemaMismatch, UnknownTable
from research_data.usecases.ports import WebPage

DOCUMENT = "tickers/MINI/.raw/documents/MINI/press-release-2025-12-31.md"
PASSAGE = "Revenue for the year was $1,000 million, up from the year before."
COMPANY = "/subjects/MINI/companies/MINI"
COMPANY_PATH = "/subjects/{subject}/companies/{ticker}"
TEST_HOSTS = ("testserver", "localhost", "127.0.0.1")
COMPOSE = Path(__file__).parents[4] / "compose.yaml"
ROUTES = {
    ("get", "/health"),
    ("post", "/subjects/{subject}/companies/{ticker}/collect"),
    ("post", "/subjects/{subject}/companies/{ticker}/documents/collect"),
    ("post", "/subjects/{subject}/companies/{ticker}/price/collect"),
    ("get", "/subjects/{subject}/companies/{ticker}/statements/{statement}/{fiscal_year}/as-filed"),
    ("post", "/subjects/{subject}/companies/{ticker}/mappings"),
    ("post", "/subjects/{subject}/companies/{ticker}/not-reported"),
    ("post", "/subjects/{subject}/companies/{ticker}/text-figures"),
    ("get", "/subjects/{subject}/tables/{table}"),
    ("post", "/subjects/{subject}/companies/{ticker}/breakdowns"),
    ("get", "/subjects/{subject}/report-tables/{table}"),
    ("post", "/subjects/{subject}/reports/place"),
    ("post", "/subjects/{subject}/reports/check"),
    ("post", "/subjects/{subject}/companies/{ticker}/web-documents"),
    ("post", "/index"),
    ("put", "/subjects/{subject}/projections/{case}"),
}
REPORT = "tickers/MINI/financials.md"
WEB_ADDRESS = "https://investor.mini.example.com/q4-2025-call"
CALL = "<p>" + "Operator: welcome to the fourth quarter call of the year. " * 10 + "</p>"
ASSUMPTIONS = {name: 5 for name in ASSUMPTION_NAMES}
NORTH_SOUTH = [{"name": "North", "tags": ["mini:NorthMember"]}, {"name": "South", "tags": ["mini:SouthMember"]}]


@pytest.fixture
def client(context_mini):
    return TestClient(build_app(ContextOperations(context_mini), allowed_hosts=TEST_HOSTS))


@pytest.fixture
def collected_client(collected_mini):
    return TestClient(build_app(ContextOperations(collected_mini), allowed_hosts=TEST_HOSTS))


@pytest.fixture
def sqlite_client(sqlite_context_mini):
    return TestClient(build_app(ContextOperations(sqlite_context_mini), allowed_hosts=TEST_HOSTS))


@pytest.fixture
def sqlite_collected_client(sqlite_collected_mini):
    return TestClient(build_app(ContextOperations(sqlite_collected_mini), allowed_hosts=TEST_HOSTS))


def mcp_call(context, name, arguments):
    async def call():
        async with Client(build_server(ContextOperations(context))) as mcp_client:
            result = await mcp_client.call_tool(name, arguments)
        assert not result.is_error
        return result.structured_content

    return anyio.run(call)


def write_document(context):
    context.files.save(DOCUMENT, PASSAGE)


def test_collect_returns_the_same_receipt_as_the_use_case(client):
    body = client.post("/subjects/MINI/companies/MINI/collect").json()
    assert body["status"] == "complete_with_gaps" and {i["name"] for i in body["line_items"]} >= {"revenue"}


def test_a_failed_collection_is_a_200_with_a_failed_receipt(client):
    assert client.post("/subjects/MINI/companies/NOPE/collect").json()["status"] == "failed"


def test_unknown_table_is_a_404(sqlite_client):
    assert sqlite_client.get("/subjects/MINI/tables/sqlite_master").status_code == 404


def test_a_rejected_mapping_is_a_200_that_says_why(client):
    client.post("/subjects/MINI/companies/MINI/collect")
    body = client.post("/subjects/MINI/companies/MINI/mappings",
                       json={"line_item": "short_term_investments", "expression": "us-gaap:Revenues"}).json()
    assert body["accepted"] is False and body["reasons"]


def test_health_says_ok(client):
    response = client.get("/health")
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


def test_table_read_returns_a_page(sqlite_collected_client):
    response = sqlite_collected_client.get("/subjects/MINI/tables/income_statement",
                                    params={"ticker": "MINI", "line_item": "revenue", "fiscal_year": 2025})
    assert response.status_code == 200
    body = response.json()
    assert body["table"] == "income_statement" and body["row_count"] == 1 and body["truncated"] is False
    assert body["rows"][0]["value"] == 1000.0 and body["rows"][0]["fiscal_year"] == 2025


def test_table_read_pages_through_query_parameters(sqlite_collected_client):
    path = "/subjects/MINI/tables/income_statement"
    everything = sqlite_collected_client.get(path).json()
    total = everything["row_count"]
    assert total > 3 and len(everything["rows"]) == total
    page = sqlite_collected_client.get(path, params={"limit": 2, "offset": 1}).json()
    assert page == {"table": "income_statement", "rows": everything["rows"][1:3], "row_count": total,
                    "truncated": True}
    last = sqlite_collected_client.get(path, params={"limit": 2, "offset": total - 2}).json()
    assert last["rows"] == everything["rows"][-2:] and last["truncated"] is False
    smallest = sqlite_collected_client.get(path, params={"limit": 0}).json()
    assert smallest["rows"] == everything["rows"][:1] and smallest["truncated"] is True


def test_table_read_returns_at_most_a_thousand_rows(client, monkeypatch):
    monkeypatch.setattr(read, "read_data", lambda *_, **__: [{"n": n} for n in range(1500)])
    body = client.get("/subjects/MINI/tables/facts", params={"limit": 5000}).json()
    assert len(body["rows"]) == 1000 and body["row_count"] == 1500 and body["truncated"] is True


def test_an_integer_column_filter_from_the_query_string_matches(sqlite_collected_client):
    body = sqlite_collected_client.get("/subjects/MINI/tables/income_statement", params={"fiscal_year": "2025"}).json()
    assert body["row_count"] > 0 and {row["fiscal_year"] for row in body["rows"]} == {2025}


def test_collect_company_matches_the_mcp_tool(context_mini, client):
    over_http = client.post(f"{COMPANY}/collect").json()
    assert over_http == mcp_call(context_mini, "collect_company", {"subject": "MINI", "ticker": "MINI"})


def test_statement_as_filed_matches_the_mcp_tool(collected_mini, collected_client):
    over_http = collected_client.get(f"{COMPANY}/statements/balance/2025/as-filed").json()
    over_mcp = mcp_call(collected_mini, "read_statement_as_filed",
                        {"subject": "MINI", "ticker": "MINI", "statement": "balance", "fiscal_year": 2025})
    assert over_http == over_mcp and over_http["rows"]


def test_propose_mapping_matches_the_mcp_tool(collected_mini, collected_client):
    proposal = {"line_item": "short_term_investments", "expression": "us-gaap:Revenues"}
    over_http = collected_client.post(f"{COMPANY}/mappings", json=proposal).json()
    over_mcp = mcp_call(collected_mini, "propose_mapping", {"subject": "MINI", "ticker": "MINI", **proposal})
    assert over_http == over_mcp and over_http["accepted"] is False


def test_declare_not_reported_is_listed_described_and_answers_like_the_use_case(collected_mini, collected_client):
    document = collected_client.get("/openapi.json").json()
    operation = document["paths"][f"{COMPANY_PATH}/not-reported"]["post"]
    assert "not reported" in operation["description"]
    refused = collected_client.post(f"{COMPANY}/not-reported", json={"line_item": "capex"})
    assert refused.status_code == 200
    over_mcp = mcp_call(collected_mini, "declare_not_reported", {"subject": "MINI", "ticker": "MINI",
                                                                 "line_item": "capex"})
    assert refused.json() == over_mcp and over_mcp["accepted"] is False
    accepted = collected_client.post(f"{COMPANY}/not-reported", json={
        "line_item": "research_development", "fiscal_year_from": 2025})
    assert accepted.json() == {"accepted": True, "reasons": [], "fiscal_years": [2025]}


def test_table_read_matches_the_mcp_tool(sqlite_collected_mini, sqlite_collected_client):
    over_http = sqlite_collected_client.get("/subjects/MINI/tables/income_statement",
                                     params={"ticker": "MINI", "fiscal_year": 2025, "limit": 3, "offset": 1}).json()
    over_mcp = mcp_call(sqlite_collected_mini, "read_data", {
        "subject": "MINI", "table": "income_statement", "ticker": "MINI", "filters": {"fiscal_year": 2025},
        "limit": 3, "offset": 1})
    assert over_http == over_mcp and over_http["truncated"] is True


def test_price_and_text_figure_match_the_mcp_tools(context_mini, client):
    write_document(context_mini)
    figure = {"name": "revenue", "period": "FY2025", "number_as_written": "1,000", "scale": "millions",
              "unit": "USD", "document": DOCUMENT, "passage": PASSAGE}
    company = {"subject": "MINI", "ticker": "MINI"}
    assert client.post(f"{COMPANY}/price/collect").json() == mcp_call(context_mini, "collect_price", company)
    assert client.post(f"{COMPANY}/text-figures", json=figure).json() == mcp_call(
        context_mini, "record_text_figure", {**company, **figure})


@pytest.mark.parametrize("path, error", [
    ("/subjects/%2E%2E/tables/companies", ".. is not a valid ticker symbol"),
    ("/subjects/ABCDEFGHIJK/tables/companies", "ABCDEFGHIJK is not a valid ticker symbol"),
    ("/subjects/NOT%20A%20TICKER/tables/companies", "NOT A TICKER is not a valid ticker symbol"),
    ("/subjects/MINI/tables/companies?ticker=../x", "../x is not a valid ticker symbol"),
    ("/subjects/MINI/tables/companies?ticker=ABCDEFGHIJK", "ABCDEFGHIJK is not a valid ticker symbol"),
    ("/subjects/MINI/companies/%2E%2E/statements/income/2025/as-filed", ".. is not a valid ticker symbol"),
    ("/subjects/ABCDEFGHIJK/companies/MINI/statements/income/2025/as-filed",
     "ABCDEFGHIJK is not a valid ticker symbol"),
])
def test_an_invalid_ticker_in_a_read_is_a_400(sqlite_context_mini, sqlite_client, path, error):
    response = sqlite_client.get(path)
    assert response.status_code == 400 and response.json() == {"error": error}
    assert not (sqlite_context_mini.workspace / "tickers").exists()


@pytest.mark.parametrize("subject, ticker, operation, tool", [
    ("MINI", "ABCDEFGHIJK", "collect", "collect_company"),
    ("%2E%2E", "MINI", "collect", "collect_company"),
    ("MINI", "%2E%2E", "documents/collect", "collect_documents"),
    ("ABCDEFGHIJK", "MINI", "price/collect", "collect_price"),
])
def test_an_invalid_ticker_in_a_collection_is_a_200_failed_receipt_like_the_mcp_tool(
        sqlite_context_mini, sqlite_client, subject, ticker, operation, tool):
    response = sqlite_client.post(f"/subjects/{subject}/companies/{ticker}/{operation}")
    assert response.status_code == 200 and response.json()["status"] == "failed"
    over_mcp = mcp_call(sqlite_context_mini, tool, {"subject": subject.replace("%2E", "."),
                                             "ticker": ticker.replace("%2E", ".")})
    assert response.json() == over_mcp
    assert not (sqlite_context_mini.workspace / "tickers").exists()


def test_an_invalid_ticker_in_a_proposal_is_a_200_refusal(context_mini, client):
    response = client.post("/subjects/MINI/companies/ABCDEFGHIJK/mappings", json={
        "line_item": "short_term_investments", "expression": "us-gaap:Revenues"})
    assert response.status_code == 200
    assert response.json() == {"accepted": False, "reasons": ["ABCDEFGHIJK is not a valid ticker symbol"],
                               "values": {}, "labels": {}}


def test_a_slash_in_a_ticker_never_reaches_the_use_case(sqlite_context_mini, sqlite_client):
    assert sqlite_client.post("/subjects/MINI/companies/..%2Fx/collect").status_code == 404
    assert not (sqlite_context_mini.workspace / "tickers").exists()


def test_an_unknown_filter_column_is_a_400(sqlite_collected_client):
    response = sqlite_collected_client.get("/subjects/MINI/tables/income_statement", params={"colour": "red"})
    assert response.status_code == 400 and response.json() == {"error": "income_statement has no column colour"}


def test_an_invalid_statement_is_a_400(collected_client):
    response = collected_client.get(f"{COMPANY}/statements/equity/2025/as-filed")
    assert response.status_code == 400 and response.json()["error"].startswith("equity is not a statement")


def test_an_unknown_table_is_a_404_with_and_without_a_database(sqlite_context_mini, sqlite_collected_client, sqlite_client):
    with_database = sqlite_collected_client.get("/subjects/MINI/tables/nope")
    assert with_database.status_code == 404
    assert with_database.json()["error"].startswith("nope is not a table; use one of companies")
    without_database = sqlite_client.get("/subjects/ZZZZ/tables/nope")
    assert without_database.status_code == 404 and without_database.json() == with_database.json()
    assert not (sqlite_context_mini.workspace / "tickers" / "ZZZZ").exists()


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


def test_the_openapi_document_lists_every_route_and_describes_every_body_field(client):
    document = client.get("/openapi.json").json()
    routes = {(method, path) for path, operations in document["paths"].items() for method in operations}
    assert routes == ROUTES
    for path, operations in document["paths"].items():
        for method, operation in operations.items():
            assert operation.get("summary", "").strip(), f"{method} {path}"
    bodies = [operation["requestBody"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[1]
              for operations in document["paths"].values() for operation in operations.values()
              if "requestBody" in operation]
    assert len(bodies) == 8
    for body in bodies:
        for field, schema in document["components"]["schemas"][body]["properties"].items():
            assert schema.get("description", "").strip(), f"{body}.{field}"
    statement = next(operation for path, operations in document["paths"].items() if "as-filed" in path
                     for operation in operations.values())
    assert "concept" in statement["description"]


def run_mode_and_report_loaded(mode, module):
    script = (f"import sys; from research_data.__main__ import main; code = main([{mode!r}]); "
              f"print(code, {module!r} in sys.modules)")
    environment = {**os.environ, "SR_SEC_USER_AGENT": PLACEHOLDER_USER_AGENT}
    finished = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True,
                              env=environment)
    return finished.stdout.strip()


def test_api_mode_does_not_load_the_mcp_sdk():
    assert run_mode_and_report_loaded("api", "mcp") == "2 False"


def test_api_mode_loads_fastapi():
    assert run_mode_and_report_loaded("api", "fastapi") == "2 True"


def test_mcp_mode_does_not_load_fastapi():
    assert run_mode_and_report_loaded("mcp", "fastapi") == "2 False"


def test_api_mode_refuses_to_start_without_a_real_user_agent(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", PLACEHOLDER_USER_AGENT)
    assert main(["api"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "SR_SEC_USER_AGENT" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_the_default_hosts_are_localhost_only(context_mini):
    local = TestClient(build_app(ContextOperations(context_mini)), base_url="http://localhost:8321")
    assert local.get("/health").json() == {"status": "ok"}
    assert TestClient(build_app(ContextOperations(context_mini)), base_url="http://127.0.0.1:8321").get("/health").status_code == 200
    assert TestClient(build_app(ContextOperations(context_mini))).get("/health").status_code == 400


def test_a_request_for_another_host_is_a_400(client):
    response = client.get("/health", headers={"Host": "evil.example"})
    assert response.status_code == 400 and response.json() == {"error": "this service only answers on localhost"}
    assert client.get("/subjects/MINI/tables/companies", headers={"Host": "evil.example:8321"}).status_code == 400


def test_a_request_from_another_website_is_a_403_and_collects_nothing(sqlite_context_mini, sqlite_client):
    response = sqlite_client.post(f"{COMPANY}/collect", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert response.json() == {"error": "requests from other websites are not accepted"}
    assert sqlite_client.get("/health", headers={"Origin": "null"}).status_code == 403
    assert not (sqlite_context_mini.workspace / "tickers").exists()


def test_a_request_from_a_local_page_is_accepted(client):
    response = client.post(f"{COMPANY}/collect", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200 and response.json()["status"] == "complete_with_gaps"


def test_a_request_without_an_origin_is_accepted(client):
    response = client.post(f"{COMPANY}/price/collect")
    assert response.status_code == 200 and response.json()["status"] == "complete"


def test_compose_publishes_the_port_on_loopback_only():
    assert re.findall(r'"([^"]*8321[^"]*)"', COMPOSE.read_text(encoding="utf-8")) == ["127.0.0.1:8321:8321"]


def test_compose_listens_on_every_container_interface():
    assert re.search(r"^\s*RESEARCH_API_HOST: 0\.0\.0\.0$", COMPOSE.read_text(encoding="utf-8"), re.MULTILINE)


def test_an_unparseable_host_is_a_400(client):
    response = client.get("/health", headers={"Host": "["})
    assert response.status_code == 400 and response.json() == {"error": "this service only answers on localhost"}


def test_an_unparseable_origin_is_a_403(client):
    response = client.get("/health", headers={"Origin": "http://["})
    assert response.status_code == 403 and response.json() == {"error": "requests from other websites are not accepted"}


@pytest.mark.parametrize("query, name", [
    ("fiscal_year=2025&fiscal_year=2024", "fiscal_year"),
    ("limit=2&limit=5", "limit"),
    ("ticker=MINI&ticker=PEER", "ticker"),
])
def test_a_repeated_query_parameter_is_a_400(collected_client, query, name):
    response = collected_client.get(f"/subjects/MINI/tables/income_statement?{query}")
    assert response.status_code == 400 and response.json() == {"error": f"{name} is given more than once"}


def test_health_answers_while_a_use_case_holds_the_lock(client):
    health = next(route.endpoint for route in client.app.routes if getattr(route, "path", None) == "/health")
    assert inspect.iscoroutinefunction(health)
    with use_case_lock:
        assert client.get("/health").json() == {"status": "ok"}


class _LockTakenByAReader:
    def __enter__(self):
        raise AssertionError("a read took the use-case lock")

    def __exit__(self, *exc_info):
        return False


def test_reads_do_not_take_the_use_case_lock(sqlite_collected_client, monkeypatch):
    monkeypatch.setattr("research_data.interfaces.http.answers.use_case_lock", _LockTakenByAReader())
    assert sqlite_collected_client.get("/subjects/MINI/tables/income_statement").status_code == 200
    assert sqlite_collected_client.get(f"{COMPANY}/statements/income/2025/as-filed").status_code == 200


def test_a_database_of_another_schema_version_is_a_409_that_says_so(sqlite_collected_mini, sqlite_collected_client):
    with sqlite3.connect(sqlite_collected_mini.database_path("MINI")) as connection:
        connection.execute("UPDATE schema_version SET version = 99")
    connection.close()
    response = sqlite_collected_client.get("/subjects/MINI/tables/income_statement")
    assert response.status_code == 409
    assert response.json() == {"error": "this database was written with schema version 99; "
                                        f"this service uses version {SCHEMA_VERSION}; "
                                        "rebuild the image with docker compose build"}


def test_a_busy_database_answers_503(sqlite_collected_mini, sqlite_collected_client, short_lock_timeout):
    with a_writer_holding_the_lock(sqlite_collected_mini.database_path("MINI")):
        response = sqlite_collected_client.get("/subjects/MINI/tables/income_statement")
    assert response.status_code == 503
    assert response.json() == {"error": "another operation is writing to this database; try again shortly"}


NOT_A_DATABASE = {"error": "this file is not a readable research database: tickers/MINI/MINI.sqlite"}


def write_a_merge_conflict_as_the_database(context):
    path = context.database_path("MINI")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("<<<<<<< HEAD\nversion https://git-lfs.github.com/spec/v1\n")


def test_a_file_that_is_not_a_research_database_is_a_409_on_reads_and_a_failed_receipt_on_collection(
        sqlite_context_mini, sqlite_client):
    write_a_merge_conflict_as_the_database(sqlite_context_mini)
    for path in ("/subjects/MINI/tables/income_statement", f"{COMPANY}/statements/income/2025/as-filed"):
        response = sqlite_client.get(path)
        assert (response.status_code, response.json()) == (409, NOT_A_DATABASE)
    collected = sqlite_client.post(f"{COMPANY}/collect")
    assert collected.status_code == 200
    assert (collected.json()["status"], collected.json()["reason"]) == ("failed", NOT_A_DATABASE["error"])


def test_a_text_figure_for_a_file_that_is_not_a_research_database_matches_the_mcp_tool(sqlite_context_mini, sqlite_client):
    write_document(sqlite_context_mini)
    write_a_merge_conflict_as_the_database(sqlite_context_mini)
    figure = {"name": "revenue", "period": "FY2025", "number_as_written": "1,000", "scale": "millions",
              "unit": "USD", "document": DOCUMENT, "passage": PASSAGE}
    refused = {"stored": False, "reason": NOT_A_DATABASE["error"], "value": None}
    response = sqlite_client.post(f"{COMPANY}/text-figures", json=figure)
    assert (response.status_code, response.json()) == (200, refused)
    assert mcp_call(sqlite_context_mini, "record_text_figure", {"subject": "MINI", "ticker": "MINI", **figure}) == refused
    assert mcp_call(sqlite_context_mini, "read_data", {"subject": "MINI", "table": "income_statement"}) == NOT_A_DATABASE


def write_report(context, prose="Operating margin was 71.3%."):
    path = context.workspace / REPORT
    path.write_text(f"# Financials\n\n{prose}\n\n<!-- table: income_statement -->\n\n<!-- end table -->\n")
    return path


def test_a_breakdown_is_proposed_and_matches_the_mcp_tool(collected_mini, collected_client):
    proposal = {"name": "segments", "members": NORTH_SOUTH, "fiscal_year_from": 2025}
    response = collected_client.post(f"{COMPANY}/breakdowns", json=proposal)
    assert response.status_code == 200
    assert response.json() == {"accepted": True, "reasons": [], "values": {"2025": {"North": 700.0, "South": 300.0}},
                               "labels": {"North": "North", "South": "South"}}
    assert response.json() == mcp_call(collected_mini, "propose_breakdown",
                                       {"subject": "MINI", "ticker": "MINI", **proposal})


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
    response = collected_client.get("/subjects/MINI/report-tables/income_statement")
    assert response.status_code == 200
    assert response.json()["markdown"].startswith("**Income statement (")
    assert response.json() == mcp_call(collected_mini, "read_table", {"subject": "MINI", "table": "income_statement"})


def test_a_report_table_takes_its_argument_from_the_query(sqlite_collected_mini, sqlite_collected_client):
    quarters = read.read_data(sqlite_collected_mini, subject="MINI", table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")
    response = sqlite_collected_client.get("/subjects/MINI/report-tables/quarter_results",
                                    params={"argument": f"FY{year}Q{number}"})
    assert response.status_code == 200
    assert response.json() == mcp_call(sqlite_collected_mini, "read_table", {
        "subject": "MINI", "table": f"quarter_results FY{year}Q{number}"})


@pytest.mark.parametrize("path, error", [
    ("/subjects/MINI/report-tables/nonsense", "nonsense is not a report table; use one of income_statement"),
    ("/subjects/MINI/report-tables/quarter_results", "quarter_results needs a quarter"),
    ("/subjects/MINI/report-tables/income_statement?argument=FY2025", "income_statement takes no argument"),
])
def test_a_report_table_that_cannot_be_built_is_a_400(collected_client, path, error):
    response = collected_client.get(path)
    assert response.status_code == 400 and response.json()["error"].startswith(error)


def test_a_report_is_placed_and_checked_like_the_mcp_tools(sqlite_collected_mini, sqlite_collected_client):
    path = write_report(sqlite_collected_mini)
    placed = sqlite_collected_client.post("/subjects/MINI/reports/place", json={"report": REPORT})
    assert placed.status_code == 200
    assert placed.json() == {"report": REPORT, "placed": ["income_statement"], "changed": ["income_statement"],
                             "problems": []}
    before = path.read_bytes()
    checked = sqlite_collected_client.post("/subjects/MINI/reports/check", json={"report": REPORT})
    assert checked.status_code == 200
    assert checked.json() == {"report": REPORT, "status": "fail", "findings": [
        {"line": 3, "text": "71.3%", "problem": "not in a built table and not recorded from text"}]}
    assert checked.json() == mcp_call(sqlite_collected_mini, "check_report", {"subject": "MINI", "report": REPORT})
    assert path.read_bytes() == before


@pytest.mark.parametrize("operation", ["place", "check"])
def test_a_report_outside_the_tickers_folder_is_a_400(collected_client, operation):
    response = collected_client.post(f"/subjects/MINI/reports/{operation}", json={"report": "notes/x.md"})
    assert response.status_code == 400
    assert response.json() == {"error": "report must lie under tickers/MINI/, not notes/x.md"}


def test_a_web_document_is_saved_and_matches_the_mcp_tool(collected_mini, collected_client):
    collected_mini.web.pages[WEB_ADDRESS] = WebPage(WEB_ADDRESS, "text/html", CALL.encode())
    page = {"url": WEB_ADDRESS, "name": "q4-2025-call"}
    response = collected_client.post(f"{COMPANY}/web-documents", json=page)
    assert response.status_code == 200
    assert response.json() == {"saved": True, "reason": None,
                               "path": "tickers/MINI/.raw/documents/MINI/web/q4-2025-call.md", "words": 100}
    assert response.json() == mcp_call(collected_mini, "save_web_document", {"subject": "MINI", "ticker": "MINI",
                                                                           **page})


def test_a_web_document_that_cannot_be_fetched_is_a_200_refusal(collected_client):
    response = collected_client.post(f"{COMPANY}/web-documents", json={"url": "https://investor.mini.example.com/gone",
                                                              "name": "gone"})
    assert response.status_code == 200
    assert response.json() == {"saved": False, "reason": "the site answered 404", "path": None, "words": 0}


def test_the_index_is_rebuilt_and_matches_the_mcp_tool(collected_mini, collected_client):
    response = collected_client.post("/index")
    assert response.status_code == 200
    assert response.json() == {"tickers": ["MINI"], "written": ["tickers.json", "INDEX.md"], "skipped": []}
    assert mcp_call(collected_mini, "update_index", {}) == {"tickers": ["MINI"], "written": [], "skipped": []}


def test_an_index_request_from_another_website_is_a_403_and_writes_nothing(sqlite_collected_mini, sqlite_collected_client):
    response = sqlite_collected_client.post("/index", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert not (sqlite_collected_mini.workspace / "tickers.json").exists()


BUSY = "another operation is writing to this database; try again shortly"
STUB_COMPANY = {"subject": "MINI", "ticker": "MINI"}
STUB_FIGURE = {"name": "revenue", "period": "FY2025", "number_as_written": "1,000", "scale": "millions",
               "unit": "USD", "document": DOCUMENT, "passage": PASSAGE}
STUB_ROUTES = [
    ("post", f"{COMPANY}/collect", {}, "collect_company", STUB_COMPANY),
    ("post", f"{COMPANY}/documents/collect", {}, "collect_documents", STUB_COMPANY),
    ("post", f"{COMPANY}/price/collect", {}, "collect_price", STUB_COMPANY),
    ("get", f"{COMPANY}/statements/income/2025/as-filed", {}, "read_statement_as_filed",
     {**STUB_COMPANY, "statement": "income", "fiscal_year": 2025}),
    ("post", f"{COMPANY}/mappings",
     {"json": {"line_item": "revenue", "expression": "us-gaap:Revenues", "fiscal_year_from": 2020}},
     "propose_mapping", {**STUB_COMPANY, "line_item": "revenue", "expression": "us-gaap:Revenues",
                         "fiscal_year_from": 2020, "fiscal_year_to": None}),
    ("post", f"{COMPANY}/not-reported", {"json": {"line_item": "revenue", "fiscal_year_to": 2022}},
     "declare_not_reported", {**STUB_COMPANY, "line_item": "revenue", "fiscal_year_from": None,
                              "fiscal_year_to": 2022}),
    ("post", f"{COMPANY}/text-figures", {"json": STUB_FIGURE}, "record_text_figure",
     {**STUB_COMPANY, **STUB_FIGURE, "scale_passage": None}),
    ("get", "/subjects/MINI/tables/income_statement",
     {"params": {"ticker": "MINI", "fiscal_year": "2025", "limit": 3, "offset": 1}}, "read_data",
     {"subject": "MINI", "table": "income_statement", "ticker": "MINI", "filters": {"fiscal_year": "2025"},
      "limit": 3, "offset": 1}),
    ("get", "/subjects/MINI/tables/income_statement", {}, "read_data",
     {"subject": "MINI", "table": "income_statement", "ticker": None, "filters": {}, "limit": DEFAULT_ROWS,
      "offset": 0}),
    ("post", f"{COMPANY}/breakdowns",
     {"json": {"name": "region", "members": NORTH_SOUTH, "fiscal_year_from": 2021}}, "propose_breakdown",
     {**STUB_COMPANY, "name": "region", "members": NORTH_SOUTH, "fiscal_year_from": 2021, "fiscal_year_to": None}),
    ("get", "/subjects/MINI/report-tables/quarter_results", {"params": {"argument": "FY2026Q2"}}, "read_table",
     {"subject": "MINI", "table": "quarter_results FY2026Q2"}),
    ("get", "/subjects/MINI/report-tables/income_statement", {}, "read_table",
     {"subject": "MINI", "table": "income_statement"}),
    ("post", "/subjects/MINI/reports/place", {"json": {"report": REPORT}}, "place_tables",
     {"subject": "MINI", "report": REPORT}),
    ("post", "/subjects/MINI/reports/check", {"json": {"report": REPORT}}, "check_report",
     {"subject": "MINI", "report": REPORT}),
    ("post", f"{COMPANY}/web-documents", {"json": {"url": WEB_ADDRESS, "name": "call"}}, "save_web_document",
     {**STUB_COMPANY, "url": WEB_ADDRESS, "name": "call"}),
    ("post", "/index", {}, "update_index", {}),
    ("put", "/subjects/MINI/projections/base", {"json": {"stage": "proposed", "assumptions": ASSUMPTIONS}},
     "compute_projections",
     {"subject": "MINI", "case": "base", "stage": "proposed", "assumptions": ASSUMPTIONS}),
]
UNLOCKED_OPERATIONS = {"read_statement_as_filed", "read_data"}


@pytest.fixture
def operations():
    return RecordingOperations()


@pytest.fixture
def stub_client(operations):
    return TestClient(build_app(operations, allowed_hosts=TEST_HOSTS))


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
    (SchemaMismatch("the schema differs"), 409, {"error": "the schema differs"}),
    (DatabaseBusy(), 503, {"error": BUSY}),
    (ValueError("that is not valid"), 400, {"error": "that is not valid"}),
    (RuntimeError("disk on fire"), 500, {"error": "internal error: RuntimeError: disk on fire"}),
])
@pytest.mark.parametrize("method, path, options, operation, arguments", STUB_ROUTES)
def test_every_error_class_has_its_response(
        stub_client, operations, method, path, options, operation, arguments, error, status, body):
    operations.failure = error
    response = getattr(stub_client, method)(path, **options)
    assert (response.status_code, response.json()) == (status, body)


@pytest.mark.parametrize("method, path, options, operation, arguments", STUB_ROUTES)
def test_the_lock_is_held_during_every_operation_except_the_two_reads(
        stub_client, operations, method, path, options, operation, arguments):
    held = []
    operations.while_running = lambda name: held.append((name, use_case_lock.locked()))
    getattr(stub_client, method)(path, **options)
    assert held == [(operation, operation not in UNLOCKED_OPERATIONS)]


def test_calls_run_one_at_a_time(stub_client, operations):
    running, overlaps = [], []

    def slowly(operation):
        running.append(operation)
        overlaps.append(len(running))
        time.sleep(0.02)
        running.pop()

    operations.while_running = slowly
    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(lambda _: stub_client.post("/index"), range(6)))
    assert [response.status_code for response in responses] == [200] * 6
    assert max(overlaps) == 1


def test_the_projection_route_describes_its_case_stage_and_assumptions(client):
    document = client.get("/openapi.json").json()
    operation = document["paths"]["/subjects/{subject}/projections/{case}"]["put"]
    case = next(entry for entry in operation["parameters"] if entry["name"] == "case")
    assert "bull" in case["description"] and "base" in case["description"] and "bear" in case["description"]
    body = document["components"]["schemas"]["ProjectionProposal"]
    assert "only after the owner has agreed" in body["properties"]["stage"]["description"]
    assert "the one to keep" not in body["properties"]["stage"]["description"]
    assumptions = body["properties"]["assumptions"]
    assert set(assumptions["properties"]) == set(ASSUMPTION_NAMES) and assumptions["additionalProperties"] is False
    assert "stores nothing" in operation["description"]


def test_a_refused_projection_is_answered_200_with_its_reasons(client):
    response = client.put("/subjects/MINI/projections/base", json={"stage": "proposed", "assumptions": {}})
    assert response.status_code == 200
    assert response.json()["accepted"] is False and "pe_year5 is missing" in response.json()["reasons"]

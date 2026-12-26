import logging
import threading
from contextlib import closing
from datetime import UTC, date, datetime

import anyio
import pytest
from fastapi.testclient import TestClient
from mcp import Client

from fakes import (
    FakeSecSource,
    InMemoryJobQueue,
    InMemoryKpiStore,
    InMemoryProjectionStore,
    InMemoryResearchStore,
    InMemoryStorage,
    RecordingOperations,
    operations_with,
    tool_server,
)
from fakes.operations import COMPANY_ANSWERS
from solidus.sources.price.source import YahooPriceSource
from solidus.sources.sec.fetch.source import HttpSecSource
from solidus.interfaces.wire.descriptions import INSTRUCTIONS
from solidus.companies.usecases.facade import CompanyPorts, CompanyService
from solidus.interfaces.http.app import build_app
from solidus.sources.sec.parse.facade import SecParser
from solidus.storage.postgres.company_store import PostgresStorage
from solidus.collection.usecases import prices, read
from solidus.collection.usecases.service import ContextOperations
from solidus.collection.usecases.declarations import declare_not_reported
from solidus.kernel.facade import ASSUMPTION_NAMES
from solidus.collection.ports.operations import DEFAULT_ROWS
from solidus.collection.ports.errors import DatabaseBusy, UnknownTable
from solidus.collection.ports.sources import SecUnavailable, WebPage
from solidus.companies.ports.facade import LoadRefused, NotFound
from solidus.explanations.ports.facade import DEFAULT_ENTRIES
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.research_items.ports.facade import DocumentRefused, ItemRefused
from solidus.kernel.facade import BreakdownFigure, Company, LineItemValue, PROJECTION_CASES, ProjectionRefused, REQUIRED_NODES
from solidus.projections.ports.facade import NoProjection
from solidus.projections.usecases.facade import ProjectionService
from solidus.threads.ports.facade import ThreadRefused
from solidus.collection.ports.company_store import READABLE_TABLES
from solidus.collection.usecases.report_tables import read_table
from solidus.app.runtime import build_context, build_operations

DOCUMENT = "MINI/press-release-2025-12-31.md"
PASSAGE = "Revenue for the year was $1,000 million, up from the year before."
TOOLS = {"collect_company", "collect_documents", "collect_price", "read_statement_as_filed",
         "propose_mapping", "declare_not_reported", "declare_no_breakdown", "record_text_figure", "read_data",
         "propose_breakdown", "read_table", "save_web_document", "compute_projections",
         "list_companies", "search_companies", "request_load", "request_refresh", "open_company",
         "set_favourite", "add_peer", "remove_peer", "job", "list_figures", "resolve_figure",
         "explain_figure", "list_explanations",
         "company_layout", "list_panel_lines", "panel_data", "save_panel", "replace_panel", "remove_panel",
         "arrange_layout", "save_section", "save_judgment", "confirm_judgment", "read_research", "read_research_item",
         "save_verdict", "read_verdict",
         "list_documents", "search_documents", "read_document",
         "save_projection_tree", "set_projection_values", "set_projection_reasoning", "settle_projection", "read_projection",
         "read_projection_tracking", "list_projections",
         "start_run", "run", "list_runs", "list_run_kinds", "run_events", "cancel_run", "continue_run",
         "report_findings", "define_kpi", "record_kpi_value", "list_kpis",
         "send_message", "retry_message", "thread", "read_kpis_by_rule", "read_usage",
         "list_layout_templates", "layout_template", "create_layout_template", "update_layout_template",
         "delete_layout_template", "choose_layout_template", "save_layout_as_template", "preview_quarter_update"}
WEB_ADDRESS = "https://investor.mini.example.com/q4-2025-call"
CALL = "<p>" + "Operator: welcome to the fourth quarter call of the year. " * 10 + "</p>"
ASSUMPTIONS = {name: 5 for name in ASSUMPTION_NAMES}
NORTH_SOUTH = [{"name": "North", "tags": ["mini:NorthMember"]}, {"name": "South", "tags": ["mini:SouthMember"]}]


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def mini_context(context_mini):
    return context_mini



async def tool_names(server):
    async with Client(server) as client:
        return {tool.name for tool in (await client.list_tools()).tools}


async def call(server, name, arguments):
    async with Client(server) as client:
        result = await client.call_tool(name, arguments)
    assert not result.is_error
    return result.structured_content


@pytest.mark.anyio
async def test_the_server_offers_exactly_the_listed_tools(mini_context):
    names = await tool_names(tool_server(operations_with(collection=ContextOperations(mini_context))))
    assert names == TOOLS


@pytest.mark.anyio
async def test_a_table_is_read_through_the_tool(collected_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "read_table", {"company": "MINI", "table": "income_statement"})
    assert result == read_table(collected_mini, company="MINI", table="income_statement")
    assert result["markdown"].startswith("**Income statement (")


@pytest.mark.anyio
@pytest.mark.parametrize("table, error", [
    ("nonsense", "nonsense is not a report table; use one of income_statement"),
    ("quarter_results", "quarter_results needs a quarter, such as quarter_results FY2026Q2"),
])
async def test_an_unknown_table_is_a_plain_refusal_not_an_internal_error(collected_mini, table, error):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "read_table", {"company": "MINI", "table": table})
    assert set(result) == {"error"} and result["error"].startswith(error)


@pytest.mark.anyio
async def test_a_breakdown_is_proposed_through_the_tool(collected_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "propose_breakdown", {
        "ticker": "MINI", "name": "segments", "members": NORTH_SOUTH, "fiscal_year_from": 2025})
    assert result == {"accepted": True, "reasons": [], "values": {"2025": {"North": 700.0, "South": 300.0}},
                      "labels": {"North": "North", "South": "South"}}


@pytest.mark.anyio
@pytest.mark.parametrize("members, reason", [
    ([{"name": "North", "tags": "mini:NorthMember"}], "North's tags must be a list of text, not one piece of text"),
    (["North"], "member 1 must be an object with a name and a list of tags"),
    ("North", "members must be a list of objects, each with a name and a list of tags"),
])
async def test_a_member_of_the_wrong_shape_is_a_plain_refusal(collected_mini, members, reason):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "propose_breakdown", {
        "ticker": "MINI", "name": "segments", "members": members})
    assert result == {"accepted": False, "reasons": [reason], "values": {}, "labels": {}}


@pytest.mark.anyio
async def test_a_web_document_is_saved_through_the_tool_and_the_answer_holds_no_text(collected_mini):
    collected_mini.web.pages[WEB_ADDRESS] = WebPage(WEB_ADDRESS, "text/html", CALL.encode())
    server = tool_server(operations_with(collection=ContextOperations(collected_mini)))
    arguments = {"ticker": "MINI", "url": WEB_ADDRESS, "name": "q4-2025-call"}
    saved = await call(server, "save_web_document", arguments)
    assert saved == {"saved": True, "reason": None, "path": "MINI/web/q4-2025-call.md",
                     "words": 100}
    refused = await call(server, "save_web_document", {**arguments, "url": "https://investor.mini.example.com/gone"})
    assert refused == {"saved": False, "reason": "the site answered 404", "path": None, "words": 0}


@pytest.mark.anyio
async def test_the_new_tools_say_what_they_need_and_what_comes_back(context_mini):
    async with Client(tool_server(operations_with(collection=ContextOperations(context_mini)))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    breakdown = tools["propose_breakdown"].description
    assert "add up to the company's revenue" in breakdown and "dimensions" in breakdown
    assert "never holds the text" in tools["save_web_document"].description
    assert "confirms every figure" not in INSTRUCTIONS
    members = tools["propose_breakdown"].input_schema["properties"]["members"]
    assert members["type"] == "array" and set(members["items"]["properties"]) == {"name", "tags"}


@pytest.mark.anyio
async def test_the_collection_tool_says_it_chooses_breakdowns(context_mini):
    async with Client(tool_server(operations_with(collection=ContextOperations(context_mini)))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert (
        "It also saves each revenue breakdown that one axis of the filed rows settles by adding up to revenue, "
        "and names them in chosen_breakdowns."
    ) in tools["collect_company"].description
    assert (
        "A collection saves a breakdown by itself when one axis adds up; propose one only for a name open_company "
        "still lists as a gap, or to replace one."
    ) in tools["propose_breakdown"].description


@pytest.mark.anyio
async def test_collect_company_tool_returns_the_receipt(mini_context):
    result = await call(tool_server(operations_with(collection=ContextOperations(mini_context))), "collect_company", {"ticker": "MINI"})
    assert result["status"] == "complete_with_gaps" and "line_items" in result


@pytest.mark.anyio
async def test_collect_documents_tool_returns_the_document_receipt(context_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(context_mini))), "collect_documents", {"ticker": "MINI"})
    assert result["status"] in {"complete", "complete_with_gaps"}
    assert set(result) == {"status", "written", "missing", "reason"} and result["written"]


@pytest.mark.anyio
async def test_collect_price_tool_returns_the_quote_date(context_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(context_mini))), "collect_price", {"ticker": "MINI"})
    assert result == {"status": "complete", "as_of": "2026-11-18", "source": "fake"}


@pytest.mark.anyio
async def test_read_statement_as_filed_tool_returns_the_rows(collected_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "read_statement_as_filed",
                        {"ticker": "MINI", "statement": "income", "fiscal_year": 2025})
    assert set(result) == {"rows"}
    assert result["rows"][0]["concept"] == "us-gaap:Revenues"


@pytest.mark.anyio
async def test_propose_mapping_tool_keys_values_by_fiscal_year_text(collected_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "propose_mapping",
                        {"ticker": "MINI", "line_item": "short_term_investments",
                         "expression": "mini:TreasuryBillsCurrent"})
    assert result == {"accepted": True, "reasons": [], "values": {"2024": 100.0, "2025": 200.0},
                      "labels": {"mini:TreasuryBillsCurrent": "Treasury bills"}}


@pytest.mark.anyio
async def test_declare_not_reported_is_listed_described_and_answers_like_the_use_case(collected_mini):
    server = tool_server(operations_with(collection=ContextOperations(collected_mini)))
    async with Client(server) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    tool = tools["declare_not_reported"]
    assert "not reported" in tool.description
    assert set(tool.input_schema["properties"]) == {
        "ticker", "line_item", "fiscal_year_from", "fiscal_year_to"}
    refused = await call(server, "declare_not_reported", {"ticker": "MINI", "line_item": "capex"})
    assert refused == declare_not_reported(collected_mini, ticker="MINI", line_item="capex").to_dict()
    assert refused["accepted"] is False
    accepted = await call(server, "declare_not_reported",
                          {"ticker": "MINI", "line_item": "research_development"})
    assert accepted == {"accepted": True, "reasons": [], "fiscal_years": [2024, 2025]}


@pytest.mark.anyio
async def test_record_text_figure_tool_stores_a_quoted_figure(collected_mini):
    collected_mini.files.save(DOCUMENT, PASSAGE)
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "record_text_figure", {
        "ticker": "MINI", "name": "revenue", "period": "FY2025", "number_as_written": "1,000",
        "scale": "millions", "unit": "USD", "document": DOCUMENT, "passage": PASSAGE})
    assert result == {"stored": True, "reason": None, "value": 1_000_000_000.0}


@pytest.mark.anyio
async def test_read_data_tool_returns_filtered_rows(collected_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "read_data", {
        "table": "income_statement", "ticker": "MINI",
        "filters": {"line_item": "revenue", "fiscal_year": 2025}})
    assert result["table"] == "income_statement" and result["row_count"] == 1 and result["truncated"] is False
    assert result["rows"][0]["value"] == 1000.0


@pytest.mark.anyio
@pytest.mark.parametrize("name, arguments, error", [
    ("read_data", {"table": "nope"}, "nope is not a table"),
    ("read_data", {"table": "income_statement", "filters": {"colour": "red"}},
     "income_statement has no column colour"),
    ("read_statement_as_filed", {"ticker": "MINI", "statement": "equity", "fiscal_year": 2025},
     "equity is not a statement"),
])
async def test_a_rejected_request_returns_an_error(collected_mini, name, arguments, error):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), name, arguments)
    assert set(result) == {"error"} and result["error"].startswith(error)


@pytest.mark.anyio
async def test_a_filter_on_ticker_reads_that_company(collected_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(collected_mini))), "read_data", {
        "table": "companies", "filters": {"ticker": "MINI"}})
    assert [row["ticker"] for row in result["rows"]] == ["MINI"]


@pytest.mark.anyio
async def test_an_unknown_table_is_an_error_before_anything_is_collected(context_mini):
    result = await call(tool_server(operations_with(collection=ContextOperations(context_mini))), "read_data", {"ticker": "ZZZZ", "table": "nope"})
    assert result["error"].startswith("nope is not a table; use one of companies")


@pytest.mark.anyio
async def test_an_unexpected_failure_returns_an_internal_error_and_logs_it(context_mini, monkeypatch, caplog):
    def broken(*_, **__):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(prices, "collect_price", broken)
    with caplog.at_level(logging.ERROR):
        result = await call(tool_server(operations_with(collection=ContextOperations(context_mini))), "collect_price", {"ticker": "MINI"})
    assert result == {"error": "internal error: RuntimeError: disk on fire"}
    assert any(record.exc_info for record in caplog.records)


@pytest.mark.anyio
async def test_read_data_pages_through_the_rows(collected_mini):
    server = tool_server(operations_with(collection=ContextOperations(collected_mini)))
    everything = await call(server, "read_data", {"table": "income_statement"})
    total = everything["row_count"]
    assert total > 3 and len(everything["rows"]) == total and everything["truncated"] is False
    page = await call(server, "read_data", {"table": "income_statement", "limit": 2, "offset": 1})
    assert page == {"table": "income_statement", "rows": everything["rows"][1:3], "row_count": total,
                    "truncated": True}
    last = await call(server, "read_data", {"table": "income_statement",
                                            "limit": 2, "offset": total - 2})
    assert last["rows"] == everything["rows"][-2:] and last["truncated"] is False
    smallest = await call(server, "read_data", {"table": "income_statement", "limit": 0})
    assert smallest["rows"] == everything["rows"][:1] and smallest["truncated"] is True


@pytest.mark.anyio
async def test_read_data_returns_at_most_a_thousand_rows(context_mini, monkeypatch):
    monkeypatch.setattr(read, "read_data", lambda *_, **__: [{"n": n} for n in range(1500)])
    result = await call(tool_server(operations_with(collection=ContextOperations(context_mini))), "read_data", {"table": "facts",
                                                                   "limit": 5000})
    assert len(result["rows"]) == 1000 and result["row_count"] == 1500 and result["truncated"] is True


@pytest.mark.anyio
async def test_every_tool_and_argument_is_described(context_mini):
    async with Client(tool_server(operations_with(collection=ContextOperations(context_mini)))) as client:
        tools = (await client.list_tools()).tools
    assert {tool.name for tool in tools} == TOOLS
    for tool in tools:
        assert tool.description and tool.description.strip(), tool.name
        for argument, schema in tool.input_schema["properties"].items():
            assert schema.get("description", "").strip(), f"{tool.name}.{argument}"
    described = [tool.description, *(schema["description"] for tool in tools
                                     for schema in tool.input_schema["properties"].values())]
    assert not any("ADDYY" in text for text in described)
    assert "concept" in next(tool.description for tool in tools if tool.name == "read_statement_as_filed")
    table_description = next(tool for tool in tools if tool.name == "read_data").input_schema["properties"]["table"]
    assert all(f"{table}" in table_description["description"] for table in READABLE_TABLES)


def test_build_operations_wires_every_area(monkeypatch, tmp_path):
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://nobody@127.0.0.1:1/nothing")
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.setenv("RESEARCH_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("RESEARCH_SEC_CACHE_DIR", str(tmp_path / "sec"))
    operations = build_operations()
    assert isinstance(operations.collection, ContextOperations)
    assert isinstance(operations.companies, CompanyService)
    assert isinstance(operations.figures, FigureService)
    assert isinstance(operations.projections, ProjectionService)


def test_build_operations_shows_saved_research_in_open_company(monkeypatch, tmp_path):
    def revenue(period_type, year, quarter, period_end):
        return LineItemValue("revenue", period_type, year, quarter, period_end, 900.0, "resolved", None, "")

    def depth_and_waiting():
        opened = operations.companies.open_company(ticker="MINI")
        return opened["depth"], opened["waiting"]

    annual = revenue("FY", 2025, None, date(2025, 12, 31))
    storage, research, jobs = InMemoryStorage(), InMemoryResearchStore(), InMemoryJobQueue()
    with closing(storage.open()) as store, store.transaction():
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), datetime.now(UTC))
        store.mark_loaded("MINI", datetime.now(UTC))
        store.replace_values("MINI", [annual])
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://nobody@127.0.0.1:1/nothing")
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.setenv("RESEARCH_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("RESEARCH_SEC_CACHE_DIR", str(tmp_path / "sec"))
    monkeypatch.setattr("solidus.app.runtime.PostgresStorage", lambda connections: storage)
    monkeypatch.setattr("solidus.app.runtime.PostgresResearchStore", lambda connections: research)
    monkeypatch.setattr("solidus.app.runtime.PostgresProjectionStore", lambda connections: InMemoryProjectionStore())
    monkeypatch.setattr("solidus.app.runtime.PostgresJobQueue", lambda connections: jobs)
    monkeypatch.setattr("solidus.app.runtime.PostgresKpiStore", lambda connections: InMemoryKpiStore())
    operations = build_operations()

    assert depth_and_waiting() == ("loaded", [])

    operations.research.save_section(company="MINI", key="call_trends", body="Guidance rose.")
    assert depth_and_waiting() == ("researched", [])

    with closing(storage.open()) as store, store.transaction():
        store.replace_values("MINI", [annual, revenue("Q", 2026, 1, date(2026, 3, 31))])
    assert depth_and_waiting() == ("researched", ["1 research items need renewal"])


def test_build_operations_shows_a_settled_projection_as_depth_figure_and_explanation(monkeypatch, tmp_path):
    storage, projections = InMemoryStorage(), InMemoryProjectionStore()
    with closing(storage.open()) as store, store.transaction():
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), datetime.now(UTC))
        store.mark_loaded("MINI", datetime.now(UTC))
        store.replace_values("MINI", [
            LineItemValue("revenue", "FY", 2025, None, date(2025, 12, 31), 900.0, "resolved", None, "")])
        store.set_price("MINI", date(2026, 12, 18), 50.0, "test")
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://nobody@127.0.0.1:1/nothing")
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.setenv("RESEARCH_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("RESEARCH_SEC_CACHE_DIR", str(tmp_path / "sec"))
    monkeypatch.setattr("solidus.app.runtime.PostgresStorage", lambda connections: storage)
    monkeypatch.setattr("solidus.app.runtime.PostgresResearchStore", lambda connections: InMemoryResearchStore())
    monkeypatch.setattr("solidus.app.runtime.PostgresProjectionStore", lambda connections: projections)
    monkeypatch.setattr("solidus.app.runtime.PostgresJobQueue", lambda connections: InMemoryJobQueue())
    monkeypatch.setattr("solidus.app.runtime.PostgresKpiStore", lambda connections: InMemoryKpiStore())
    operations = build_operations()
    nodes = [{"name": name, "label": name, "unit": "count"} for name in REQUIRED_NODES]
    entries = [{"node": name, "fiscal_year": year, "value": 10.0} for name in REQUIRED_NODES for year in range(2026, 2031)]
    address = {"source": "projection", "name": "base/revenue", "period_type": "FY"}

    operations.projections.save_projection_tree(
        company="MINI", nodes=nodes, base_fiscal_year=None, values={case: entries for case in PROJECTION_CASES})
    operations.projections.set_projection_reasoning(
        company="MINI", lens="value", rationale="Units grow.", basis=dict.fromkeys(REQUIRED_NODES, "Units grow."))
    operations.projections.settle_projection(company="MINI")

    assert operations.companies.open_company(ticker="MINI")["depth"] == "projected"
    points = operations.figures.resolve_figure(company="MINI", **address)["points"]
    assert [(point["value"], point["status"]) for point in points] == [(10.0, "projected")] * 5
    assert operations.explanations.explain_figure(ticker="MINI", **address)["entry"] is not None


@pytest.fixture
def kpis():
    return InMemoryKpiStore()


@pytest.fixture
def operations_with_a_kpi(monkeypatch, tmp_path, kpis):
    storage, release = InMemoryStorage(), tmp_path / "documents" / DOCUMENT
    release.parent.mkdir(parents=True)
    release.write_text("Stores | 2025 | 2024\nStores opened in the year | 42 | 37\n")
    with closing(storage.open()) as store, store.transaction():
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), datetime.now(UTC))
        store.mark_loaded("MINI", datetime.now(UTC))
        store.replace_values("MINI", [
            LineItemValue("revenue", "FY", 2025, None, date(2025, 12, 31), 900.0, "resolved", None, "")])
        store.set_price("MINI", date(2026, 12, 18), 50.0, "test")
        store.add_document("MINI", "press_release", "", date(2025, 12, 31), DOCUMENT)
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://nobody@127.0.0.1:1/nothing")
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.setenv("RESEARCH_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("RESEARCH_SEC_CACHE_DIR", str(tmp_path / "sec"))
    monkeypatch.setattr("solidus.app.runtime.PostgresStorage", lambda connections: storage)
    monkeypatch.setattr("solidus.app.runtime.PostgresResearchStore", lambda connections: InMemoryResearchStore())
    monkeypatch.setattr("solidus.app.runtime.PostgresProjectionStore", lambda connections: InMemoryProjectionStore())
    monkeypatch.setattr("solidus.app.runtime.PostgresJobQueue", lambda connections: InMemoryJobQueue())
    monkeypatch.setattr("solidus.app.runtime.PostgresKpiStore", lambda connections: kpis)
    operations = build_operations()
    operations.kpis.define_kpi(company="MINI", name="stores_opened", label="Stores opened",
                               meaning="Stores opened in the year.", unit="count", period_type="FY",
                               where_reported="press_release")
    return operations


def record_stores_opened(operations):
    operations.kpis.record_kpi_value(company="MINI", name="stores_opened", period="FY2025", number_as_written="42",
                                     scale="units", document=DOCUMENT,
                                     passage="Stores opened in the year | 42 | 37", scale_passage=None)


def test_build_operations_shows_a_kpi_as_waiting_until_its_value_is_recorded(operations_with_a_kpi):
    def waiting():
        return operations_with_a_kpi.companies.open_company(ticker="MINI")["waiting"]

    assert waiting() == ["FY2025 filed, 1 KPI not yet read"]

    record_stores_opened(operations_with_a_kpi)

    assert waiting() == []


def test_build_operations_lists_and_resolves_a_kpi_read_from_a_saved_document(operations_with_a_kpi, kpis):
    address = {"company": "MINI", "source": "kpi", "name": "stores_opened", "period_type": "FY"}
    listed = operations_with_a_kpi.figures.list_figures(ticker="MINI")
    assert {"address": address, "label": "Stores opened", "unit": "count"} in listed

    record_stores_opened(operations_with_a_kpi)

    assert operations_with_a_kpi.figures.resolve_figure(**address)["points"] == [
        {"fiscal_year": 2025, "fiscal_quarter": None, "period_end": "2025-12-31", "value": 42.0, "status": "resolved"}]
    [value] = kpis.values("MINI", "stores_opened")
    assert (value.document, value.row_label, value.cell_position) == (DOCUMENT, "Stores opened in the year", 1)


def test_build_operations_lets_a_judgment_and_a_projection_name_a_kpi(operations_with_a_kpi):
    record_stores_opened(operations_with_a_kpi)
    reported = {"source": "kpi", "name": "stores_opened", "period_type": "FY"}
    nodes = [{"name": name, "label": name, "unit": "count"} for name in REQUIRED_NODES]
    nodes[0]["reported"] = reported

    judgment = operations_with_a_kpi.research.save_judgment(
        company="MINI", target="kpi:stores_opened", level="fine", text="Steady.",
        sources=[{"kind": "table", "ref": "balance_sheet"}])
    projection = operations_with_a_kpi.projections.save_projection_tree(
        company="MINI", nodes=nodes, base_fiscal_year=None, values={})

    assert judgment["item"] == "judgment:kpi:stores_opened"
    assert next(node for node in projection["nodes"] if node["name"] == nodes[0]["name"])["reported"] == reported


def test_build_context_wires_the_real_adapters_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://nobody@127.0.0.1:1/nothing")
    monkeypatch.setenv("RESEARCH_DOCUMENTS_DIR", str(tmp_path / "documents"))
    monkeypatch.setenv("RESEARCH_SEC_CACHE_DIR", str(tmp_path / "sec"))
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.setenv("SR_YEARS_OF_HISTORY", "3")
    context = build_context()
    assert context.years == 3
    context.files.save("MINI/probe.md", "kept")
    assert (tmp_path / "documents" / "MINI" / "probe.md").read_text() == "kept"
    assert isinstance(context.storage, PostgresStorage) and context.raw_tables is context.storage
    assert isinstance(context.sec, HttpSecSource) and isinstance(context.prices, YahooPriceSource)
    assert context.now().tzinfo is UTC


def test_the_instructions_say_calls_run_side_by_side():
    assert INSTRUCTIONS.endswith("Calls for different companies run side by side; one writing call at a time holds a company.")
    assert "one at a time within" not in INSTRUCTIONS


@pytest.mark.anyio
async def test_the_proposal_tool_explains_the_labels_it_returns(context_mini):
    async with Client(tool_server(operations_with(collection=ContextOperations(context_mini)))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert "the labels show the company's wording for each tag" in tools["propose_mapping"].description


@pytest.mark.anyio
async def test_the_proposal_tool_warns_against_putting_debt_in_an_other_bucket(context_mini):
    async with Client(tool_server(operations_with(collection=ContextOperations(context_mini)))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert ('A debt or short-term-investment line must be assigned to its own line item, never to an "other" '
            "bucket, because the service treats a debt line item with no line as no debt."
            ) in tools["propose_mapping"].description



@pytest.mark.anyio
async def test_the_text_figure_period_says_whose_name_for_the_fiscal_year_it_takes(context_mini):
    async with Client(tool_server(operations_with(collection=ContextOperations(context_mini)))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    period = tools["record_text_figure"].input_schema["properties"]["period"]["description"]
    assert "the company's own name for the year" in period


BUSY = "another operation is writing to this database; try again shortly"
STUB_COMPANY = {"ticker": "MINI"}
STUB_FIGURE = {"name": "revenue", "period": "FY2025", "number_as_written": "1,000", "scale": "millions",
               "unit": "USD", "document": DOCUMENT, "passage": PASSAGE}
STUB_RESOLVE = {"company": "MINI", "source": "breakdown", "name": "segments/Europe, Middle East and Africa",
                "period_type": "FY"}
STUB_VERDICT = {"company": "MINI", "business_fundamentals": "passes", "management": "fails", "body": "Ten answers."}
STUB_JUDGMENT = {"company": "MINI", "target": "panel:7", "level": "fine", "text": "Steady.",
                 "sources": [{"kind": "table", "ref": "balance_sheet"}]}
STUB_NODES = [{"name": "revenue", "label": "Revenue", "unit": "USD"}]
STUB_ENTRIES = [{"node": "revenue", "fiscal_year": 2027, "value": 1.0}]
STUB_TOOLS = [
    ("collect_company", STUB_COMPANY, STUB_COMPANY),
    ("collect_documents", STUB_COMPANY, STUB_COMPANY),
    ("collect_price", STUB_COMPANY, STUB_COMPANY),
    ("read_statement_as_filed", {**STUB_COMPANY, "statement": "income", "fiscal_year": 2025},
     {**STUB_COMPANY, "statement": "income", "fiscal_year": 2025}),
    ("propose_mapping", {**STUB_COMPANY, "line_item": "revenue", "expression": "us-gaap:Revenues",
                         "fiscal_year_from": 2020},
     {**STUB_COMPANY, "line_item": "revenue", "expression": "us-gaap:Revenues", "fiscal_year_from": 2020,
      "fiscal_year_to": None}),
    ("declare_not_reported", {**STUB_COMPANY, "line_item": "revenue", "fiscal_year_to": 2022},
     {**STUB_COMPANY, "line_item": "revenue", "fiscal_year_from": None, "fiscal_year_to": 2022}),
    ("declare_no_breakdown", {**STUB_COMPANY, "name": "channels"}, {**STUB_COMPANY, "name": "channels"}),
    ("record_text_figure", {**STUB_COMPANY, **STUB_FIGURE}, {**STUB_COMPANY, **STUB_FIGURE, "scale_passage": None}),
    ("read_data", {"table": "income_statement", "ticker": "MINI",
                   "filters": {"fiscal_year": 2025}, "limit": 3, "offset": 1},
     {"table": "income_statement", "ticker": "MINI", "filters": {"fiscal_year": 2025},
      "limit": 3, "offset": 1}),
    ("read_data", {"table": "income_statement"},
     {"table": "income_statement", "ticker": None, "filters": None, "limit": DEFAULT_ROWS,
      "offset": 0}),
    ("propose_breakdown", {**STUB_COMPANY, "name": "region", "members": NORTH_SOUTH, "fiscal_year_from": 2021},
     {**STUB_COMPANY, "name": "region", "members": NORTH_SOUTH, "fiscal_year_from": 2021, "fiscal_year_to": None}),
    ("read_table", {"company": "MINI", "table": "quarter_results FY2026Q2"},
     {"company": "MINI", "table": "quarter_results FY2026Q2"}),
    ("save_web_document", {**STUB_COMPANY, "url": WEB_ADDRESS, "name": "call"},
     {**STUB_COMPANY, "url": WEB_ADDRESS, "name": "call"}),
    ("compute_projections", {"company": "MINI", "case": "base", "stage": "proposed", "assumptions": ASSUMPTIONS},
     {"company": "MINI", "case": "base", "stage": "proposed", "assumptions": ASSUMPTIONS}),
    ("list_companies", {}, {}),
    ("search_companies", {"query": "mini"}, {"query": "mini"}),
    ("request_load", STUB_COMPANY, STUB_COMPANY),
    ("request_refresh", STUB_COMPANY, STUB_COMPANY),
    ("open_company", STUB_COMPANY, STUB_COMPANY),
    ("set_favourite", {**STUB_COMPANY, "favourite": True}, {**STUB_COMPANY, "favourite": True}),
    ("add_peer", {**STUB_COMPANY, "peer": "PEER"}, {**STUB_COMPANY, "peer": "PEER"}),
    ("remove_peer", {**STUB_COMPANY, "peer": "PEER"}, {**STUB_COMPANY, "peer": "PEER"}),
    ("job", {"job_id": 7}, {"job_id": 7}),
    ("list_figures", STUB_COMPANY, STUB_COMPANY),
    ("resolve_figure", STUB_RESOLVE, STUB_RESOLVE),
    ("explain_figure", {**STUB_COMPANY, "source": "metric", "name": "roic_pct"},
     {**STUB_COMPANY, "source": "metric", "name": "roic_pct", "period_type": "FY"}),
    ("list_explanations", {"kind": "status"}, {"kind": "status", "limit": DEFAULT_ENTRIES, "offset": 0}),
    ("save_section", {"company": "MINI", "key": "business", "body": "Sells shoes."},
     {"company": "MINI", "key": "business", "body": "Sells shoes."}),
    ("save_judgment", STUB_JUDGMENT, STUB_JUDGMENT),
    ("confirm_judgment", {"company": "MINI", "target": "panel:7"}, {"company": "MINI", "target": "panel:7"}),
    ("read_research", {"company": "MINI"}, {"company": "MINI", "include_text": False, "limit": 50, "offset": 0}),
    ("read_research_item", {"company": "MINI", "item": "section:business"},
     {"company": "MINI", "item": "section:business"}),
    ("save_verdict", STUB_VERDICT, STUB_VERDICT),
    ("read_verdict", {"company": "MINI"}, {"company": "MINI"}),
    ("list_documents", {"company": "MINI"}, {"company": "MINI", "kind": None, "limit": 50, "offset": 0}),
    ("search_documents", {"company": "MINI", "query": "debt"},
     {"company": "MINI", "query": "debt", "kind": None, "path": None, "limit": 20, "offset": 0}),
    ("read_document", {"company": "MINI", "path": "MINI/a.md"},
     {"company": "MINI", "path": "MINI/a.md", "from_line": 1, "to_line": None}),
    ("save_projection_tree", {"company": "MINI", "nodes": STUB_NODES},
     {"company": "MINI", "nodes": STUB_NODES, "base_fiscal_year": None, "values": None}),
    ("set_projection_values", {"company": "MINI", "case": "base", "values": STUB_ENTRIES},
     {"company": "MINI", "case": "base", "values": STUB_ENTRIES}),
    ("set_projection_reasoning", {"company": "MINI", "lens": "value"},
     {"company": "MINI", "lens": "value", "rationale": None, "basis": None}),
    ("settle_projection", {"company": "MINI"}, {"company": "MINI"}),
    ("read_projection", {"company": "MINI"}, {"company": "MINI"}),
    ("read_projection_tracking", {"company": "MINI"}, {"company": "MINI"}),
    ("list_projections", {},
     {"query": None, "case": None, "status": None, "min_return_pct": None, "limit": 50, "offset": 0}),
    ("send_message", {"company": "MINI", "text": "Why?"},
     {"company": "MINI", "text": "Why?", "follow_up_to": None}),
    ("retry_message", {"company": "MINI", "message_id": 3}, {"company": "MINI", "message_id": 3}),
    ("thread", {"company": "MINI"}, {"company": "MINI", "search": None, "limit": 20, "offset": 0}),
]


@pytest.fixture
def operations():
    return RecordingOperations()


async def call_raw(operations, name, arguments):
    async with Client(tool_server(operations_with(collection=operations, companies=operations, figures=operations,
                                              explanations=operations, research=operations,
                                                projections=operations, documents=operations,
                                                threads=operations))) as client:
        return (await client.call_tool(name, arguments)).structured_content


@pytest.mark.anyio
@pytest.mark.parametrize("tool, arguments, passed", STUB_TOOLS)
async def test_every_tool_passes_its_arguments_to_the_operation(operations, tool, arguments, passed):
    await call_raw(operations, tool, arguments)
    assert operations.calls == [(tool, passed)]


@pytest.mark.anyio
async def test_the_answer_of_a_statement_read_is_wrapped_as_rows(operations):
    answer = await call_raw(operations, "read_statement_as_filed", STUB_TOOLS[3][1])
    assert answer == {"rows": [{"row": "read_statement_as_filed"}]}


@pytest.mark.anyio
async def test_the_list_and_the_search_are_wrapped_for_a_tool(operations):
    assert await call_raw(operations, "list_companies", {}) == {"companies": COMPANY_ANSWERS["list_companies"]}
    assert await call_raw(operations, "search_companies", {"query": "m"}) == {
        "matches": COMPANY_ANSWERS["search_companies"]}


@pytest.mark.anyio
async def test_a_load_requested_through_the_tool_answers_the_job_the_route_answers(mini_sec):
    ports = CompanyPorts(FakeSecSource(mini_sec), SecParser(), InMemoryStorage(), InMemoryJobQueue(), (),
                         lambda: datetime(2026, 12, 5, 12, 0, tzinfo=UTC))
    server = tool_server(operations_with(companies=CompanyService(ports)))
    from_tool = await call(server, "request_load", {"ticker": "MINI"})
    from_route = TestClient(build_app(operations_with(companies=CompanyService(ports)),
                                      allowed_hosts=("testserver",))).post("/api/companies/MINI/load").json()
    assert list(from_tool) == ["id", "kind", "company", "status", "progress", "error", "created_at",
                               "started_at", "finished_at"]
    assert {**from_tool, "id": 0} == {**from_route, "id": 0}


@pytest.mark.anyio
async def test_the_answer_of_an_operation_is_the_tool_result(operations):
    assert await call_raw(operations, "collect_company", STUB_COMPANY) == {"operation": "collect_company"}


@pytest.mark.anyio
@pytest.mark.parametrize("error, answer", [
    (UnknownTable("nope is not a table"), {"error": "nope is not a table"}),
    (DatabaseBusy(), {"error": BUSY}),
    (ValueError("that is not valid"), {"error": "that is not valid"}),
    (NotFound("COST is not loaded"), {"error": "COST is not loaded"}),
    (UnknownFigure("ZZZZ is not loaded"), {"error": "ZZZZ is not loaded"}),
    (LoadRefused("TSM files no US GAAP annual report"), {"error": "TSM files no US GAAP annual report"}),
    (SecUnavailable(503, "https://data.sec.gov/x"), {"error": str(SecUnavailable(503, "https://data.sec.gov/x"))}),
    (ItemRefused(["a is wrong", "b is wrong"]),
     {"error": "a is wrong; b is wrong", "reasons": ["a is wrong", "b is wrong"]}),
    (DocumentRefused(["a is wrong", "b is wrong"]),
     {"error": "a is wrong; b is wrong", "reasons": ["a is wrong", "b is wrong"]}),
    (RuntimeError("disk on fire"), {"error": "internal error: RuntimeError: disk on fire"}),
    (NoProjection("MINI has no projection"), {"error": "MINI has no projection"}),
    (ProjectionRefused(["one", "two"]), {"error": "one; two", "reasons": ["one", "two"]}),
    (ThreadRefused(["one", "two"]), {"error": "one; two", "reasons": ["one", "two"]}),
])
@pytest.mark.parametrize("tool, arguments, passed", STUB_TOOLS)
async def test_every_error_class_has_its_answer(operations, tool, arguments, passed, error, answer):
    operations.failure = error
    assert await call_raw(operations, tool, arguments) == answer


@pytest.mark.anyio
async def test_two_tool_calls_run_side_by_side(operations):
    both_inside = threading.Barrier(2, timeout=5)
    operations.while_running = lambda operation: both_inside.wait()
    answers = []

    async def collect(ticker):
        answers.append(await call_raw(operations, "collect_company", {"ticker": ticker}))

    async with anyio.create_task_group() as calls:
        calls.start_soon(collect, "MINI")
        calls.start_soon(collect, "COST")
    assert answers == [{"operation": "collect_company"}] * 2


@pytest.mark.anyio
async def test_a_refused_projection_returns_every_reason(operations):
    operations.failure = ProjectionRefused(["no price", "no revenue"])

    assert await call_raw(operations, "read_projection", {"company": "MINI"}) == {
        "error": "no price; no revenue", "reasons": ["no price", "no revenue"]}


@pytest.mark.anyio
async def test_compute_projections_lists_its_ten_required_assumptions(context_mini):
    async with Client(tool_server(operations_with(collection=ContextOperations(context_mini)))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    tool = tools["compute_projections"]
    assumptions = tool.input_schema["properties"]["assumptions"]
    assert set(assumptions["properties"]) == set(ASSUMPTION_NAMES) and len(ASSUMPTION_NAMES) == 10
    assert set(assumptions["required"]) == set(ASSUMPTION_NAMES) and assumptions["additionalProperties"] is False
    assert all(entry["type"] == "number" and entry["description"] for entry in assumptions["properties"].values())
    assert set(tool.input_schema["required"]) == {"company", "case", "stage", "assumptions"}
    assert "stores nothing" in tool.description and "latest fiscal year" in tool.description


@pytest.mark.anyio
async def test_the_table_descriptions_name_the_projection_tables(context_mini):
    async with Client(tool_server(operations_with(collection=ContextOperations(context_mini)))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    read_data = tools["read_data"].input_schema["properties"]["table"]["description"]
    assert "projections:" in read_data and "projection_years:" in read_data
    table = tools["read_table"].input_schema["properties"]["table"]["description"]
    for name in ("projection_assumptions", "projection_case", "projection_summary"):
        assert name in table
    assert "projection_case also takes a case" in table and "compute_projections" in table


def mini_figure_operations() -> FigureService:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.upsert_company(Company("MINI", "0000000002", "Mini Corp", "1231"), datetime(2026, 12, 6, tzinfo=UTC))
        store.replace_values("MINI", [LineItemValue("revenue", "FY", 2025, None, date(2025, 12, 31),
                                                    1000.0, "resolved", None, "")])
    return FigureService(storage, store_figure_sources)


@pytest.mark.anyio
async def test_the_figures_are_wrapped_for_a_tool(operations):
    assert await call_raw(operations, "list_figures", STUB_COMPANY) == {"figures": [{"row": "list_figures"}]}


@pytest.mark.anyio
async def test_a_figure_resolved_through_the_tool_is_the_series_the_route_answers():
    figures = mini_figure_operations()
    request = {"company": "MINI", "source": "line_item", "name": "revenue", "period_type": "FY"}
    from_tool = await call(tool_server(operations_with(figures=figures)), "resolve_figure", request)
    from_route = TestClient(build_app(operations_with(figures=figures), allowed_hosts=("testserver",))
                            ).post("/api/figures/resolve", json=request).json()
    assert from_tool == from_route
    assert from_tool["label"] == "Revenue" and len(from_tool["points"]) == 1


@pytest.mark.anyio
async def test_an_unknown_figure_is_a_plain_error_through_the_tool():
    server = tool_server(operations_with(figures=mini_figure_operations()))
    async with Client(server) as client:
        result = await client.call_tool("resolve_figure", {
            "company": "MINI", "source": "line_item", "name": "revenu", "period_type": "FY"})
    assert result.structured_content == {"error": "MINI has no line_item figure named revenu with period type FY"}

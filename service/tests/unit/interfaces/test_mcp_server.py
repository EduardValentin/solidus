import logging
import sqlite3
from datetime import UTC

import pytest
from mcp import Client

from database_states import a_writer_holding_the_lock
from fakes import RecordingOperations
from research_data.__main__ import main
from research_data.config import PLACEHOLDER_USER_AGENT
from research_data.fetch.price_source import YahooPriceSource
from research_data.fetch.sec_source import HttpSecSource
from research_data.interfaces.descriptions import INSTRUCTIONS
from research_data.interfaces.mcp_server import build_server
from research_data.interfaces.serial import use_case_lock
from research_data.store.sqlite_store import SCHEMA_VERSION, TABLES
from research_data.usecases import prices, read
from research_data.usecases.context_operations import ContextOperations
from research_data.usecases.declarations import declare_not_reported
from research_data.usecases.projections import ASSUMPTION_NAMES
from research_data.usecases.operations import DEFAULT_ROWS
from research_data.usecases.errors import DatabaseBusy, SchemaMismatch, UnknownTable
from research_data.usecases.ports import WebPage
from research_data.usecases.report_tables import read_table
from research_data.runtime import build_context

DOCUMENT = "tickers/MINI/.raw/documents/MINI/press-release-2025-12-31.md"
PASSAGE = "Revenue for the year was $1,000 million, up from the year before."
TOOLS = {"collect_company", "collect_documents", "collect_price", "read_statement_as_filed",
         "propose_mapping", "declare_not_reported", "record_text_figure", "read_data",
         "propose_breakdown", "read_table", "place_tables", "check_report", "save_web_document", "update_index",
         "compute_projections"}
REPORT = "tickers/MINI/financials.md"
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


@pytest.fixture
def sqlite_mini_context(sqlite_context_mini):
    return sqlite_context_mini


async def tool_names(server):
    async with Client(server) as client:
        return {tool.name for tool in (await client.list_tools()).tools}


async def call(server, name, arguments):
    async with Client(server) as client:
        result = await client.call_tool(name, arguments)
    assert not result.is_error
    return result.structured_content


def write_report(context, prose="Operating margin was 71.3%."):
    path = context.workspace / REPORT
    path.write_text(f"# Financials\n\n{prose}\n\n<!-- table: income_statement -->\n\n<!-- end table -->\n")
    return path


@pytest.mark.anyio
async def test_the_server_offers_fifteen_tools(mini_context):
    names = await tool_names(build_server(ContextOperations(mini_context)))
    assert names == TOOLS and len(names) == 15


@pytest.mark.anyio
async def test_a_table_is_read_through_the_tool(collected_mini):
    result = await call(build_server(ContextOperations(collected_mini)), "read_table", {"subject": "MINI", "table": "income_statement"})
    assert result == read_table(collected_mini, subject="MINI", table="income_statement")
    assert result["markdown"].startswith("**Income statement (")


@pytest.mark.anyio
@pytest.mark.parametrize("table, error", [
    ("nonsense", "nonsense is not a report table; use one of income_statement"),
    ("quarter_results", "quarter_results needs a quarter, such as quarter_results FY2026Q2"),
])
async def test_an_unknown_table_is_a_plain_refusal_not_an_internal_error(collected_mini, table, error):
    result = await call(build_server(ContextOperations(collected_mini)), "read_table", {"subject": "MINI", "table": table})
    assert set(result) == {"error"} and result["error"].startswith(error)


@pytest.mark.anyio
async def test_placing_and_checking_a_report_through_the_tools(sqlite_collected_mini):
    server = build_server(ContextOperations(sqlite_collected_mini))
    path = write_report(sqlite_collected_mini)
    placed = await call(server, "place_tables", {"subject": "MINI", "report": REPORT})
    assert placed == {"report": REPORT, "placed": ["income_statement"], "changed": ["income_statement"],
                      "problems": []}
    assert "**Income statement (" in path.read_text()
    before = path.read_bytes()
    checked = await call(server, "check_report", {"subject": "MINI", "report": REPORT})
    assert checked == {"report": REPORT, "status": "fail", "findings": [
        {"line": 3, "text": "71.3%", "problem": "not in a built table and not recorded from text"}]}
    assert path.read_bytes() == before


@pytest.mark.anyio
@pytest.mark.parametrize("tool", ["place_tables", "check_report"])
async def test_a_report_outside_the_tickers_folder_is_a_plain_refusal(collected_mini, tool):
    result = await call(build_server(ContextOperations(collected_mini)), tool, {"subject": "MINI", "report": "notes/x.md"})
    assert result == {"error": "report must lie under tickers/MINI/, not notes/x.md"}


@pytest.mark.anyio
async def test_a_breakdown_is_proposed_through_the_tool(collected_mini):
    result = await call(build_server(ContextOperations(collected_mini)), "propose_breakdown", {
        "subject": "MINI", "ticker": "MINI", "name": "segments", "members": NORTH_SOUTH, "fiscal_year_from": 2025})
    assert result == {"accepted": True, "reasons": [], "values": {"2025": {"North": 700.0, "South": 300.0}},
                      "labels": {"North": "North", "South": "South"}}


@pytest.mark.anyio
@pytest.mark.parametrize("members, reason", [
    ([{"name": "North", "tags": "mini:NorthMember"}], "North's tags must be a list of text, not one piece of text"),
    (["North"], "member 1 must be an object with a name and a list of tags"),
    ("North", "members must be a list of objects, each with a name and a list of tags"),
])
async def test_a_member_of_the_wrong_shape_is_a_plain_refusal(collected_mini, members, reason):
    result = await call(build_server(ContextOperations(collected_mini)), "propose_breakdown", {
        "subject": "MINI", "ticker": "MINI", "name": "segments", "members": members})
    assert result == {"accepted": False, "reasons": [reason], "values": {}, "labels": {}}


@pytest.mark.anyio
async def test_a_web_document_is_saved_through_the_tool_and_the_answer_holds_no_text(collected_mini):
    collected_mini.web.pages[WEB_ADDRESS] = WebPage(WEB_ADDRESS, "text/html", CALL.encode())
    server = build_server(ContextOperations(collected_mini))
    arguments = {"subject": "MINI", "ticker": "MINI", "url": WEB_ADDRESS, "name": "q4-2025-call"}
    saved = await call(server, "save_web_document", arguments)
    assert saved == {"saved": True, "reason": None, "path": "tickers/MINI/.raw/documents/MINI/web/q4-2025-call.md",
                     "words": 100}
    refused = await call(server, "save_web_document", {**arguments, "url": "https://investor.mini.example.com/gone"})
    assert refused == {"saved": False, "reason": "the site answered 404", "path": None, "words": 0}


@pytest.mark.anyio
async def test_the_index_is_rebuilt_through_the_tool(sqlite_collected_mini):
    result = await call(build_server(ContextOperations(sqlite_collected_mini)), "update_index", {})
    assert result == {"tickers": ["MINI"], "written": ["tickers.json", "INDEX.md"], "skipped": []}
    assert (sqlite_collected_mini.workspace / "INDEX.md").is_file()


@pytest.mark.anyio
async def test_the_new_tools_say_what_they_need_and_what_comes_back(context_mini):
    async with Client(build_server(ContextOperations(context_mini))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    breakdown = tools["propose_breakdown"].description
    assert "add up to the company's revenue" in breakdown and "dimensions" in breakdown
    assert "never holds the text" in tools["save_web_document"].description
    check = tools["check_report"].description
    assert "changes nothing" in check
    for problem in ("not in a built table and not recorded from text", "the figure's scale cannot be read",
                    'write the scale or "per share" with this figure',
                    "write the unit with this figure; a unit in a table heading is not read"):
        assert problem in check
    assert "a number written with none of those marks is not checked" in check
    assert "confirms every figure" not in INSTRUCTIONS
    assert "per-share wording" in INSTRUCTIONS
    assert "the amount has no scale of its own but is joined to a later amount" in check
    assert "left out of both files" in tools["update_index"].description
    assert tools["update_index"].input_schema["properties"] == {}
    members = tools["propose_breakdown"].input_schema["properties"]["members"]
    assert members["type"] == "array" and set(members["items"]["properties"]) == {"name", "tags"}


@pytest.mark.anyio
async def test_collect_company_tool_returns_the_receipt(mini_context):
    result = await call(build_server(ContextOperations(mini_context)), "collect_company", {"subject": "MINI", "ticker": "MINI"})
    assert result["status"] == "complete_with_gaps" and "line_items" in result


@pytest.mark.anyio
async def test_collect_documents_tool_returns_the_document_receipt(context_mini):
    result = await call(build_server(ContextOperations(context_mini)), "collect_documents", {"subject": "MINI", "ticker": "MINI"})
    assert result["status"] in {"complete", "complete_with_gaps"}
    assert set(result) == {"status", "written", "missing", "reason"} and result["written"]


@pytest.mark.anyio
async def test_collect_price_tool_returns_the_quote_date(context_mini):
    result = await call(build_server(ContextOperations(context_mini)), "collect_price", {"subject": "MINI", "ticker": "MINI"})
    assert result == {"status": "complete", "as_of": "2026-11-18", "source": "fake"}


@pytest.mark.anyio
async def test_read_statement_as_filed_tool_returns_the_rows(collected_mini):
    result = await call(build_server(ContextOperations(collected_mini)), "read_statement_as_filed",
                        {"subject": "MINI", "ticker": "MINI", "statement": "income", "fiscal_year": 2025})
    assert set(result) == {"rows"}
    assert result["rows"][0]["concept"] == "us-gaap:Revenues"


@pytest.mark.anyio
async def test_propose_mapping_tool_keys_values_by_fiscal_year_text(collected_mini):
    result = await call(build_server(ContextOperations(collected_mini)), "propose_mapping",
                        {"subject": "MINI", "ticker": "MINI", "line_item": "short_term_investments",
                         "expression": "mini:TreasuryBillsCurrent"})
    assert result == {"accepted": True, "reasons": [], "values": {"2024": 100.0, "2025": 200.0},
                      "labels": {"mini:TreasuryBillsCurrent": "Treasury bills"}}


@pytest.mark.anyio
async def test_declare_not_reported_is_listed_described_and_answers_like_the_use_case(collected_mini):
    server = build_server(ContextOperations(collected_mini))
    async with Client(server) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    tool = tools["declare_not_reported"]
    assert "not reported" in tool.description
    assert set(tool.input_schema["properties"]) == {
        "subject", "ticker", "line_item", "fiscal_year_from", "fiscal_year_to"}
    refused = await call(server, "declare_not_reported", {"subject": "MINI", "ticker": "MINI", "line_item": "capex"})
    assert refused == declare_not_reported(collected_mini, subject="MINI", ticker="MINI", line_item="capex").to_dict()
    assert refused["accepted"] is False
    accepted = await call(server, "declare_not_reported",
                          {"subject": "MINI", "ticker": "MINI", "line_item": "research_development"})
    assert accepted == {"accepted": True, "reasons": [], "fiscal_years": [2024, 2025]}


@pytest.mark.anyio
async def test_record_text_figure_tool_stores_a_quoted_figure(collected_mini):
    collected_mini.files.save(DOCUMENT, PASSAGE)
    result = await call(build_server(ContextOperations(collected_mini)), "record_text_figure", {
        "subject": "MINI", "ticker": "MINI", "name": "revenue", "period": "FY2025", "number_as_written": "1,000",
        "scale": "millions", "unit": "USD", "document": DOCUMENT, "passage": PASSAGE})
    assert result == {"stored": True, "reason": None, "value": 1_000_000_000.0}


@pytest.mark.anyio
async def test_read_data_tool_returns_filtered_rows(sqlite_collected_mini):
    result = await call(build_server(ContextOperations(sqlite_collected_mini)), "read_data", {
        "subject": "MINI", "table": "income_statement", "ticker": "MINI",
        "filters": {"line_item": "revenue", "fiscal_year": 2025}})
    assert result["table"] == "income_statement" and result["row_count"] == 1 and result["truncated"] is False
    assert result["rows"][0]["value"] == 1000.0


@pytest.mark.anyio
@pytest.mark.parametrize("name, arguments, error", [
    ("read_data", {"subject": "NOT A TICKER", "table": "companies"}, "NOT A TICKER is not a valid ticker symbol"),
    ("read_data", {"subject": "MINI", "table": "nope"}, "nope is not a table"),
    ("read_data", {"subject": "MINI", "table": "income_statement", "filters": {"colour": "red"}},
     "income_statement has no column colour"),
    ("read_statement_as_filed", {"subject": "MINI", "ticker": "MINI", "statement": "equity", "fiscal_year": 2025},
     "equity is not a statement"),
])
async def test_a_rejected_request_returns_an_error(sqlite_collected_mini, name, arguments, error):
    result = await call(build_server(ContextOperations(sqlite_collected_mini)), name, arguments)
    assert set(result) == {"error"} and result["error"].startswith(error)


@pytest.mark.anyio
async def test_a_filter_on_ticker_reads_that_company(sqlite_collected_mini):
    result = await call(build_server(ContextOperations(sqlite_collected_mini)), "read_data", {
        "subject": "MINI", "table": "companies", "filters": {"ticker": "MINI"}})
    assert [row["ticker"] for row in result["rows"]] == ["MINI"]


@pytest.mark.anyio
async def test_an_unknown_table_is_an_error_before_any_database_exists(sqlite_context_mini):
    result = await call(build_server(ContextOperations(sqlite_context_mini)), "read_data", {"subject": "ZZZZ", "table": "nope"})
    assert result["error"].startswith("nope is not a table; use one of companies")
    assert not (sqlite_context_mini.workspace / "tickers").exists()


@pytest.mark.anyio
async def test_an_unexpected_failure_returns_an_internal_error_and_logs_it(context_mini, monkeypatch, caplog):
    def broken(*_, **__):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(prices, "collect_price", broken)
    with caplog.at_level(logging.ERROR):
        result = await call(build_server(ContextOperations(context_mini)), "collect_price", {"subject": "MINI", "ticker": "MINI"})
    assert result == {"error": "internal error: RuntimeError: disk on fire"}
    assert any(record.exc_info for record in caplog.records)


@pytest.mark.anyio
async def test_read_data_pages_through_the_rows(sqlite_collected_mini):
    server = build_server(ContextOperations(sqlite_collected_mini))
    everything = await call(server, "read_data", {"subject": "MINI", "table": "income_statement"})
    total = everything["row_count"]
    assert total > 3 and len(everything["rows"]) == total and everything["truncated"] is False
    page = await call(server, "read_data", {"subject": "MINI", "table": "income_statement", "limit": 2, "offset": 1})
    assert page == {"table": "income_statement", "rows": everything["rows"][1:3], "row_count": total,
                    "truncated": True}
    last = await call(server, "read_data", {"subject": "MINI", "table": "income_statement",
                                            "limit": 2, "offset": total - 2})
    assert last["rows"] == everything["rows"][-2:] and last["truncated"] is False
    smallest = await call(server, "read_data", {"subject": "MINI", "table": "income_statement", "limit": 0})
    assert smallest["rows"] == everything["rows"][:1] and smallest["truncated"] is True


@pytest.mark.anyio
async def test_read_data_returns_at_most_a_thousand_rows(context_mini, monkeypatch):
    monkeypatch.setattr(read, "read_data", lambda *_, **__: [{"n": n} for n in range(1500)])
    result = await call(build_server(ContextOperations(context_mini)), "read_data", {"subject": "MINI", "table": "facts",
                                                                   "limit": 5000})
    assert len(result["rows"]) == 1000 and result["row_count"] == 1500 and result["truncated"] is True


@pytest.mark.anyio
async def test_printing_during_a_call_never_reaches_standard_output(context_mini, monkeypatch, capsys):
    def noisy(*_, **__):
        print("a library talking")
        return {"status": "complete", "as_of": "2026-11-18", "source": "noisy"}

    monkeypatch.setattr(prices, "collect_price", noisy)
    await call(build_server(ContextOperations(context_mini)), "collect_price", {"subject": "MINI", "ticker": "MINI"})
    captured = capsys.readouterr()
    assert captured.out == "" and "a library talking" in captured.err


@pytest.mark.anyio
async def test_every_tool_and_argument_is_described(context_mini):
    async with Client(build_server(ContextOperations(context_mini))) as client:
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
    assert all(f"{table}" in table_description["description"] for table in TABLES)


def test_build_context_wires_the_real_adapters_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("RESEARCH_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.setenv("SR_YEARS_OF_HISTORY", "3")
    context = build_context()
    assert context.years == 3
    context.files.save("probe.txt", "kept")
    context.store("MINI").close()
    assert (tmp_path / "probe.txt").read_text() == "kept" and (tmp_path / "tickers" / "MINI" / "MINI.sqlite").is_file()
    assert context.raw_tables is context.storage
    assert isinstance(context.sec, HttpSecSource) and isinstance(context.prices, YahooPriceSource)
    assert context.now().tzinfo is UTC


def test_mcp_mode_refuses_to_start_without_a_real_user_agent(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", PLACEHOLDER_USER_AGENT)
    assert main(["mcp"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "SR_SEC_USER_AGENT" in captured.err
    assert len(captured.err.strip().splitlines()) == 1



@pytest.mark.anyio
async def test_the_proposal_tool_explains_the_labels_it_returns(context_mini):
    async with Client(build_server(ContextOperations(context_mini))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert "the labels show the company's wording for each tag" in tools["propose_mapping"].description


@pytest.mark.anyio
async def test_the_proposal_tool_warns_against_putting_debt_in_an_other_bucket(context_mini):
    async with Client(build_server(ContextOperations(context_mini))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert ('A debt or short-term-investment line must be assigned to its own line item, never to an "other" '
            "bucket, because the service treats a debt line item with no line as no debt."
            ) in tools["propose_mapping"].description


@pytest.mark.anyio
async def test_a_database_of_another_schema_version_is_an_error_that_says_so(sqlite_collected_mini):
    with sqlite3.connect(sqlite_collected_mini.database_path("MINI")) as connection:
        connection.execute("UPDATE schema_version SET version = 99")
    connection.close()
    result = await call(build_server(ContextOperations(sqlite_collected_mini)), "read_data", {"subject": "MINI", "table": "income_statement"})
    assert result == {"error": f"this database was written with schema version 99; this service uses version {SCHEMA_VERSION}; rebuild the image with docker compose build"}


@pytest.mark.anyio
async def test_a_busy_database_is_an_error_message(sqlite_collected_mini, short_lock_timeout):
    with a_writer_holding_the_lock(sqlite_collected_mini.database_path("MINI")):
        result = await call(build_server(ContextOperations(sqlite_collected_mini)), "read_data", {"subject": "MINI", "table": "income_statement"})
    assert result == {"error": "another operation is writing to this database; try again shortly"}


@pytest.mark.anyio
async def test_the_text_figure_period_says_whose_name_for_the_fiscal_year_it_takes(context_mini):
    async with Client(build_server(ContextOperations(context_mini))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    period = tools["record_text_figure"].input_schema["properties"]["period"]["description"]
    assert "the company's own name for the year" in period


BUSY = "another operation is writing to this database; try again shortly"
STUB_COMPANY = {"subject": "MINI", "ticker": "MINI"}
STUB_FIGURE = {"name": "revenue", "period": "FY2025", "number_as_written": "1,000", "scale": "millions",
               "unit": "USD", "document": DOCUMENT, "passage": PASSAGE}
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
    ("record_text_figure", {**STUB_COMPANY, **STUB_FIGURE}, {**STUB_COMPANY, **STUB_FIGURE, "scale_passage": None}),
    ("read_data", {"subject": "MINI", "table": "income_statement", "ticker": "MINI",
                   "filters": {"fiscal_year": 2025}, "limit": 3, "offset": 1},
     {"subject": "MINI", "table": "income_statement", "ticker": "MINI", "filters": {"fiscal_year": 2025},
      "limit": 3, "offset": 1}),
    ("read_data", {"subject": "MINI", "table": "income_statement"},
     {"subject": "MINI", "table": "income_statement", "ticker": None, "filters": None, "limit": DEFAULT_ROWS,
      "offset": 0}),
    ("propose_breakdown", {**STUB_COMPANY, "name": "region", "members": NORTH_SOUTH, "fiscal_year_from": 2021},
     {**STUB_COMPANY, "name": "region", "members": NORTH_SOUTH, "fiscal_year_from": 2021, "fiscal_year_to": None}),
    ("read_table", {"subject": "MINI", "table": "quarter_results FY2026Q2"},
     {"subject": "MINI", "table": "quarter_results FY2026Q2"}),
    ("place_tables", {"subject": "MINI", "report": REPORT}, {"subject": "MINI", "report": REPORT}),
    ("check_report", {"subject": "MINI", "report": REPORT}, {"subject": "MINI", "report": REPORT}),
    ("save_web_document", {**STUB_COMPANY, "url": WEB_ADDRESS, "name": "call"},
     {**STUB_COMPANY, "url": WEB_ADDRESS, "name": "call"}),
    ("update_index", {}, {}),
    ("compute_projections", {"subject": "MINI", "case": "base", "stage": "proposed", "assumptions": ASSUMPTIONS},
     {"subject": "MINI", "case": "base", "stage": "proposed", "assumptions": ASSUMPTIONS}),
]


@pytest.fixture
def operations():
    return RecordingOperations()


async def call_raw(operations, name, arguments):
    async with Client(build_server(operations)) as client:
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
async def test_the_answer_of_an_operation_is_the_tool_result(operations):
    assert await call_raw(operations, "collect_company", STUB_COMPANY) == {"operation": "collect_company"}


@pytest.mark.anyio
@pytest.mark.parametrize("error, answer", [
    (UnknownTable("nope is not a table"), {"error": "nope is not a table"}),
    (SchemaMismatch("the schema differs"), {"error": "the schema differs"}),
    (DatabaseBusy(), {"error": BUSY}),
    (ValueError("that is not valid"), {"error": "that is not valid"}),
    (RuntimeError("disk on fire"), {"error": "internal error: RuntimeError: disk on fire"}),
])
@pytest.mark.parametrize("tool, arguments, passed", STUB_TOOLS)
async def test_every_error_class_has_its_answer(operations, tool, arguments, passed, error, answer):
    operations.failure = error
    assert await call_raw(operations, tool, arguments) == answer


@pytest.mark.anyio
@pytest.mark.parametrize("tool, arguments, passed", STUB_TOOLS)
async def test_the_lock_is_held_during_every_operation(operations, tool, arguments, passed):
    held = []
    operations.while_running = lambda name: held.append((name, use_case_lock.locked()))
    await call_raw(operations, tool, arguments)
    assert held == [(tool, True)]


@pytest.mark.anyio
async def test_compute_projections_lists_its_ten_required_assumptions(context_mini):
    async with Client(build_server(ContextOperations(context_mini))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    tool = tools["compute_projections"]
    assumptions = tool.input_schema["properties"]["assumptions"]
    assert set(assumptions["properties"]) == set(ASSUMPTION_NAMES) and len(ASSUMPTION_NAMES) == 10
    assert set(assumptions["required"]) == set(ASSUMPTION_NAMES) and assumptions["additionalProperties"] is False
    assert all(entry["type"] == "number" and entry["description"] for entry in assumptions["properties"].values())
    assert set(tool.input_schema["required"]) == {"subject", "case", "stage", "assumptions"}
    assert "stores nothing" in tool.description and "latest fiscal year" in tool.description


@pytest.mark.anyio
async def test_the_table_descriptions_name_the_projection_tables(context_mini):
    async with Client(build_server(ContextOperations(context_mini))) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    read_data = tools["read_data"].input_schema["properties"]["table"]["description"]
    assert "projections:" in read_data and "projection_years:" in read_data
    table = tools["read_table"].input_schema["properties"]["table"]["description"]
    for name in ("projection_assumptions", "projection_case", "projection_summary"):
        assert name in table
    assert "projection_case also takes a case" in table and "compute_projections" in table

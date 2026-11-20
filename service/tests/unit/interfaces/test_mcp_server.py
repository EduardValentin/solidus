import logging
import sqlite3
import sys
from datetime import UTC

import pytest
from mcp import Client

from database_states import a_writer_holding_the_lock
from research_data.__main__ import main
from research_data.config import PLACEHOLDER_USER_AGENT
from research_data.fetch.price_source import YahooPriceSource
from research_data.fetch.sec_source import HttpSecSource
from research_data.interfaces.mcp_server import build_server
from research_data.store.sqlite_store import TABLES
from research_data.usecases import prices, read
from research_data.usecases.declarations import declare_not_reported
from research_data.usecases.runtime import build_context

DOCUMENT = "tickers/MINI/.raw/documents/MINI/press-release-2025-12-31.md"
PASSAGE = "Revenue for the year was $1,000 million, up from the year before."
TOOLS = {"collect_company", "collect_documents", "collect_price", "read_statement_as_filed",
         "propose_mapping", "declare_not_reported", "record_text_figure", "read_data"}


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
async def test_server_exposes_exactly_the_eight_operations(mini_context):
    names = await tool_names(build_server(mini_context))
    assert names == TOOLS and len(names) == 8


@pytest.mark.anyio
async def test_collect_company_tool_returns_the_receipt(mini_context):
    result = await call(build_server(mini_context), "collect_company", {"subject": "MINI", "ticker": "MINI"})
    assert result["status"] == "complete_with_gaps" and "line_items" in result


@pytest.mark.anyio
async def test_collect_documents_tool_returns_the_document_receipt(context_mini):
    result = await call(build_server(context_mini), "collect_documents", {"subject": "MINI", "ticker": "MINI"})
    assert result["status"] in {"complete", "complete_with_gaps"}
    assert set(result) == {"status", "written", "missing", "reason"} and result["written"]


@pytest.mark.anyio
async def test_collect_price_tool_returns_the_quote_date(context_mini):
    result = await call(build_server(context_mini), "collect_price", {"subject": "MINI", "ticker": "MINI"})
    assert result == {"status": "complete", "as_of": "2026-11-18", "source": "fake"}


@pytest.mark.anyio
async def test_read_statement_as_filed_tool_returns_the_rows(collected_mini):
    result = await call(build_server(collected_mini), "read_statement_as_filed",
                        {"subject": "MINI", "ticker": "MINI", "statement": "income", "fiscal_year": 2025})
    assert set(result) == {"rows"}
    assert result["rows"][0]["concept"] == "us-gaap:Revenues"


@pytest.mark.anyio
async def test_propose_mapping_tool_keys_values_by_fiscal_year_text(collected_mini):
    result = await call(build_server(collected_mini), "propose_mapping",
                        {"subject": "MINI", "ticker": "MINI", "line_item": "short_term_investments",
                         "expression": "mini:TreasuryBillsCurrent"})
    assert result == {"accepted": True, "reasons": [], "values": {"2024": 100.0, "2025": 200.0},
                      "labels": {"mini:TreasuryBillsCurrent": "Treasury bills"}}


@pytest.mark.anyio
async def test_declare_not_reported_is_listed_described_and_answers_like_the_use_case(collected_mini):
    server = build_server(collected_mini)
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
async def test_record_text_figure_tool_stores_a_quoted_figure(context_mini):
    document = context_mini.workspace / DOCUMENT
    document.parent.mkdir(parents=True)
    document.write_text(PASSAGE, encoding="utf-8")
    result = await call(build_server(context_mini), "record_text_figure", {
        "subject": "MINI", "ticker": "MINI", "name": "revenue", "period": "FY2025", "number_as_written": "1,000",
        "scale": "millions", "unit": "USD", "document": DOCUMENT, "passage": PASSAGE})
    assert result == {"stored": True, "reason": None, "value": 1_000_000_000.0}


@pytest.mark.anyio
async def test_read_data_tool_returns_filtered_rows(collected_mini):
    result = await call(build_server(collected_mini), "read_data", {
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
async def test_a_rejected_request_returns_an_error(collected_mini, name, arguments, error):
    result = await call(build_server(collected_mini), name, arguments)
    assert set(result) == {"error"} and result["error"].startswith(error)


@pytest.mark.anyio
async def test_a_filter_on_ticker_reads_that_company(collected_mini):
    result = await call(build_server(collected_mini), "read_data", {
        "subject": "MINI", "table": "companies", "filters": {"ticker": "MINI"}})
    assert [row["ticker"] for row in result["rows"]] == ["MINI"]


@pytest.mark.anyio
async def test_an_unknown_table_is_an_error_before_any_database_exists(context_mini):
    result = await call(build_server(context_mini), "read_data", {"subject": "ZZZZ", "table": "nope"})
    assert result["error"].startswith("nope is not a table; use one of companies")
    assert not (context_mini.workspace / "tickers").exists()


@pytest.mark.anyio
async def test_an_unexpected_failure_returns_an_internal_error_and_logs_it(context_mini, monkeypatch, caplog):
    def broken(*_, **__):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(prices, "collect_price", broken)
    with caplog.at_level(logging.ERROR):
        result = await call(build_server(context_mini), "collect_price", {"subject": "MINI", "ticker": "MINI"})
    assert result == {"error": "internal error: RuntimeError: disk on fire"}
    assert any(record.exc_info for record in caplog.records)


@pytest.mark.anyio
async def test_read_data_pages_through_the_rows(collected_mini):
    server = build_server(collected_mini)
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
    result = await call(build_server(context_mini), "read_data", {"subject": "MINI", "table": "facts",
                                                                   "limit": 5000})
    assert len(result["rows"]) == 1000 and result["row_count"] == 1500 and result["truncated"] is True


@pytest.mark.anyio
async def test_printing_during_a_call_never_reaches_standard_output(context_mini, monkeypatch, capsys):
    def noisy(*_, **__):
        print("a library talking")
        return {"status": "complete", "as_of": "2026-11-18", "source": "noisy"}

    monkeypatch.setattr(prices, "collect_price", noisy)
    await call(build_server(context_mini), "collect_price", {"subject": "MINI", "ticker": "MINI"})
    captured = capsys.readouterr()
    assert captured.out == "" and "a library talking" in captured.err


@pytest.mark.anyio
async def test_every_tool_and_argument_is_described(context_mini):
    async with Client(build_server(context_mini)) as client:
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
    assert context.workspace == tmp_path and context.years == 3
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
    async with Client(build_server(context_mini)) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert "the labels show the company's wording for each tag" in tools["propose_mapping"].description


@pytest.mark.anyio
async def test_the_proposal_tool_warns_against_putting_debt_in_an_other_bucket(context_mini):
    async with Client(build_server(context_mini)) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert ('A debt or short-term-investment line must be assigned to its own line item, never to an "other" '
            "bucket, because the service treats a debt line item with no line as no debt."
            ) in tools["propose_mapping"].description


@pytest.mark.anyio
async def test_a_database_of_another_schema_version_is_an_error_that_says_so(collected_mini):
    with sqlite3.connect(collected_mini.database_path("MINI")) as connection:
        connection.execute("UPDATE schema_version SET version = 99")
    connection.close()
    result = await call(build_server(collected_mini), "read_data", {"subject": "MINI", "table": "income_statement"})
    assert result == {"error": "this database was written with schema version 99; this service uses version 1"}


@pytest.mark.anyio
async def test_a_busy_database_is_an_error_message(collected_mini, short_lock_timeout):
    with a_writer_holding_the_lock(collected_mini.database_path("MINI")):
        result = await call(build_server(collected_mini), "read_data", {"subject": "MINI", "table": "income_statement"})
    assert result == {"error": "another operation is writing to this database; try again shortly"}


@pytest.mark.anyio
async def test_the_text_figure_period_says_whose_name_for_the_fiscal_year_it_takes(context_mini):
    async with Client(build_server(context_mini)) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    period = tools["record_text_figure"].input_schema["properties"]["period"]["description"]
    assert "the company's own name for the year" in period

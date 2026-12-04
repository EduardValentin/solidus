import sqlite3
from contextlib import closing

import pytest

from database_states import kill_a_writer_mid_write
from research_data.domain.records import LineItemMapping
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.errors import UnknownColumn, UnknownTable
from research_data.usecases.ports.company_store import READABLE_TABLES
from research_data.usecases.collect_company import collect_company
from research_data.usecases.read import read_data, read_page, read_statement_as_filed
from research_data.usecases.derivation import save_mapping


def test_statement_as_filed_shows_what_is_unassigned(collected_mini):
    rows = read_statement_as_filed(collected_mini, subject="MINI", ticker="MINI", statement="balance", fiscal_year=2025)
    bills = next(r for r in rows if r["concept"] == "mini:TreasuryBillsCurrent")
    assert bills == {**bills, "label": "Treasury bills", "value": 200.0, "assigned_to": None}


def test_statement_as_filed_lists_the_years_rows_in_presentation_order(collected_mini):
    rows = read_statement_as_filed(collected_mini, subject="mini", ticker="mini", statement="income", fiscal_year=2025)
    assert [r["position"] for r in rows] == sorted(r["position"] for r in rows)
    revenue = rows[0]
    assert revenue == {"position": revenue["position"], "depth": revenue["depth"], "label": revenue["label"],
                       "concept": "us-gaap:Revenues", "is_total": False, "negated": False, "value": 1000.0,
                       "unit": "USD", "assigned_to": "revenue"}
    assert {r["concept"]: r["assigned_to"] for r in rows}["us-gaap:InterestIncomeExpenseNonoperatingNet"] is None


def test_a_line_under_a_claimed_total_is_assigned_through_its_ancestor(collected_mini):
    save_mapping(collected_mini.store("MINI"), "MINI", LineItemMapping(
        "other_assets", "us-gaap:AssetsCurrent", None, None, "agent"))
    collect_company(collected_mini, subject="MINI", ticker="MINI")
    rows = read_statement_as_filed(collected_mini, subject="MINI", ticker="MINI", statement="balance", fiscal_year=2025)
    assigned = {r["concept"]: r["assigned_to"] for r in rows}
    assert assigned["mini:TreasuryBillsCurrent"] == "other_assets"
    assert assigned["us-gaap:CashAndCashEquivalentsAtCarryingValue"] == "cash"


def test_statement_as_filed_of_an_uncollected_company_is_empty_and_creates_nothing(sqlite_context_mini):
    assert read_statement_as_filed(sqlite_context_mini, subject="MINI", ticker="MINI", statement="income",
                                   fiscal_year=2025) == []
    assert not (sqlite_context_mini.workspace / "tickers").exists()


def test_an_unknown_statement_is_rejected(collected_mini):
    with pytest.raises(ValueError):
        read_statement_as_filed(collected_mini, subject="MINI", ticker="MINI", statement="equity", fiscal_year=2025)


def test_read_data_passes_filters_through_and_uppercases_names(sqlite_collected_mini):
    [row] = read_data(sqlite_collected_mini, subject="mini", table="income_statement", ticker="mini",
                      filters={"line_item": "revenue", "fiscal_year": 2025})
    assert row["value"] == 1000.0 and row["ticker"] == "MINI"


def test_read_data_of_a_missing_database_is_empty_and_creates_nothing(sqlite_context_mini):
    assert read_data(sqlite_context_mini, subject="MINI", table="income_statement") == []
    assert not (sqlite_context_mini.workspace / "tickers").exists()


@pytest.mark.parametrize("table, filters, error", [
    ("nope", {}, UnknownTable),
    ("income_statement", {"colour": "red"}, UnknownColumn),
])
def test_read_data_rejects_an_unknown_table_or_column(sqlite_collected_mini, table, filters, error):
    with pytest.raises(error):
        read_data(sqlite_collected_mini, subject="MINI", table=table, filters=filters)


def test_a_ticker_filter_is_an_ordinary_column_filter(sqlite_collected_mini):
    rows = read_data(sqlite_collected_mini, subject="MINI", table="companies", filters={"ticker": "MINI"})
    assert [row["ticker"] for row in rows] == ["MINI"]
    assert read_data(sqlite_collected_mini, subject="MINI", table="companies", ticker="MINI",
                     filters={"ticker": "OTHER"}) == []


def test_an_unknown_table_is_rejected_before_any_database_exists(sqlite_context_mini):
    with pytest.raises(UnknownTable, match="nope is not a table; use one of companies, "):
        read_data(sqlite_context_mini, subject="MINI", table="nope")
    assert not (sqlite_context_mini.workspace / "tickers").exists()


def test_any_filter_on_a_known_table_without_a_database_reads_nothing(sqlite_context_mini):
    assert read_data(sqlite_context_mini, subject="MINI", table="income_statement", filters={"colour": "red"}) == []


def test_a_line_item_of_another_statement_does_not_assign_a_row(collected_mini):
    save_mapping(collected_mini.store("MINI"), "MINI", LineItemMapping(
        "interest_expense", "mini:TreasuryBillsCurrent", None, None, "agent"))
    collect_company(collected_mini, subject="MINI", ticker="MINI")
    rows = read_statement_as_filed(collected_mini, subject="MINI", ticker="MINI", statement="balance", fiscal_year=2025)
    assert next(r for r in rows if r["concept"] == "mini:TreasuryBillsCurrent")["assigned_to"] is None


def test_reads_leave_the_database_file_byte_for_byte_unchanged(sqlite_collected_mini):
    path = sqlite_collected_mini.database_path("MINI")
    before = path.read_bytes()
    read_data(sqlite_collected_mini, subject="MINI", table="income_statement")
    read_page(sqlite_collected_mini, subject="MINI", table="quarters")
    read_statement_as_filed(sqlite_collected_mini, subject="MINI", ticker="MINI", statement="balance", fiscal_year=2025)
    assert path.read_bytes() == before


def test_an_empty_database_file_reads_as_not_collected(sqlite_context_mini):
    path = sqlite_context_mini.database_path("MINI")
    path.parent.mkdir(parents=True)
    path.touch()
    assert read_data(sqlite_context_mini, subject="MINI", table="income_statement") == []
    assert read_statement_as_filed(sqlite_context_mini, subject="MINI", ticker="MINI", statement="income",
                                   fiscal_year=2025) == []
    assert path.read_bytes() == b""


def test_a_statement_read_sees_one_state_of_the_database(sqlite_collected_mini, monkeypatch):
    path = sqlite_collected_mini.database_path("MINI")
    rows = SqliteStore.rows
    writes = []

    def rows_then_a_concurrent_write(store, *arguments, **filters):
        found = rows(store, *arguments, **filters)
        if not writes:
            with closing(sqlite3.connect(path, timeout=0, isolation_level=None)) as writer:
                try:
                    writer.execute("UPDATE filed_row SET value = value + 1")
                    writes.append("committed")
                except sqlite3.OperationalError as error:
                    writes.append(str(error))
        return found

    monkeypatch.setattr(SqliteStore, "rows", rows_then_a_concurrent_write)
    statement = read_statement_as_filed(sqlite_collected_mini, subject="MINI", ticker="MINI", statement="income",
                                        fiscal_year=2025)
    assert writes == ["database is locked"]
    assert next(r for r in statement if r["concept"] == "us-gaap:Revenues")["value"] == 1000.0


def test_a_read_after_a_killed_first_creation_reads_as_not_collected(sqlite_context_mini):
    path = sqlite_context_mini.database_path("MINI")
    path.parent.mkdir(parents=True)
    assert kill_a_writer_mid_write(path).exists()
    assert path.stat().st_size > 0
    assert read_data(sqlite_context_mini, subject="MINI", table="income_statement") == []
    assert read_statement_as_filed(sqlite_context_mini, subject="MINI", ticker="MINI", statement="income",
                                   fiscal_year=2025) == []


LINE_ITEM_VALUE_COLUMNS = ("ticker", "line_item", "statement", "period_type", "fiscal_year", "fiscal_quarter",
                           "period_end", "value", "status", "expression", "detail")
STATEMENT_ORDER = ("ticker", "fiscal_year", "line_item")


def test_the_readable_tables_and_their_columns_are_pinned():
    assert list(READABLE_TABLES) == [
        "companies", "peer_links", "income_statement", "balance_sheet", "cash_flow", "quarters", "metrics",
        "segments", "filed_statement", "mappings", "declarations", "breakdowns", "breakdown_figures", "checks",
        "insider_transactions", "documents", "text_figures", "price", "filings", "facts", "splits", "projections",
        "projection_years"]
    assert {name: (table.columns, table.order) for name, table in READABLE_TABLES.items()} == {
        "companies": (("ticker", "cik", "name", "fiscal_year_end", "collected_at", "favourite", "loaded_at",
                       "refreshed_at"), ("ticker",)),
        "peer_links": (("ticker", "peer"), ("ticker", "peer")),
        "income_statement": (LINE_ITEM_VALUE_COLUMNS, STATEMENT_ORDER),
        "balance_sheet": (LINE_ITEM_VALUE_COLUMNS, STATEMENT_ORDER),
        "cash_flow": (LINE_ITEM_VALUE_COLUMNS, STATEMENT_ORDER),
        "quarters": (LINE_ITEM_VALUE_COLUMNS, ("ticker", "fiscal_year", "fiscal_quarter", "period_type", "line_item")),
        "metrics": (("ticker", "metric", "period_type", "fiscal_year", "fiscal_quarter", "value", "inputs",
                     "inputs_not_reported"), ("ticker", "fiscal_year", "fiscal_quarter", "period_type", "metric")),
        "segments": (("ticker", "accession", "concept", "concept_label", "dimensions", "member_labels",
                      "period_start", "period_end", "value"), ("ticker", "accession", "concept")),
        "filed_statement": (("ticker", "fiscal_year", "accession", "statement", "position", "depth", "concept",
                             "label", "is_total", "period_start", "period_end", "value", "negated", "unit"),
                            ("ticker", "accession", "statement", "position", "period_end")),
        "mappings": (("ticker", "line_item", "expression", "fiscal_year_from", "fiscal_year_to", "origin"),
                     ("ticker",)),
        "declarations": (("ticker", "line_item", "fiscal_year_from", "fiscal_year_to"),
                         ("ticker", "line_item", "fiscal_year_from", "fiscal_year_to")),
        "breakdowns": (("ticker", "name", "line_item", "members", "fiscal_year_from", "fiscal_year_to"),
                       ("ticker",)),
        "breakdown_figures": (("ticker", "breakdown", "member", "position", "fiscal_year", "period_end", "value",
                               "share_pct", "growth_pct"), ("ticker", "breakdown", "fiscal_year", "position")),
        "checks": (("ticker", "name", "fiscal_year", "status", "detail"), ("ticker", "name", "fiscal_year")),
        "insider_transactions": (("ticker", "accession", "form", "insider", "role", "date", "code", "direction",
                                  "shares", "price", "open_market"),
                                 ("ticker", "date", "insider", "code", "shares", "accession", "price")),
        "documents": (("ticker", "kind", "accession", "period_end", "path", "url", "saved_at"), ("ticker", "path")),
        "text_figures": (("ticker", "name", "period", "value", "unit", "document", "passage", "passage_sha256",
                          "source_url", "saved_at"), ("ticker", "name", "period")),
        "price": (("ticker", "as_of", "close", "source"), ("ticker",)),
        "filings": (("ticker", "accession", "form", "filed", "period_end", "primary_document", "items"),
                    ("ticker", "filed", "accession")),
        "facts": (("ticker", "concept", "unit", "period_start", "period_end", "value", "accession", "form", "filed"),
                  ("ticker", "concept", "period_end", "filed", "period_start", "unit", "accession", "value")),
        "splits": (("ticker", "date", "ratio"), ("ticker", "date")),
        "projections": (("ticker", "scenario", "stage", "revenue_growth_pct_year1", "revenue_growth_pct_year5",
                         "net_margin_pct_year1", "net_margin_pct_year5", "fcf_margin_pct_year1",
                         "fcf_margin_pct_year5", "share_count_change_pct", "dividend_per_share_year1",
                         "dividend_growth_pct", "pe_year5", "base_fiscal_year", "price", "price_as_of",
                         "dividends_per_share_total", "share_price_year5", "yearly_return_pct", "computed_at"),
                        ("ticker", "scenario")),
        "projection_years": (("ticker", "scenario", "year_offset", "fiscal_year", "revenue", "diluted_shares",
                              "revenue_growth_pct", "net_margin_pct", "net_income", "fcf_margin_pct", "fcf", "eps",
                              "dividend_per_share"), ("ticker", "scenario", "year_offset")),
    }

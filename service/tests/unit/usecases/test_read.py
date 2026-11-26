import sqlite3
from contextlib import closing

import pytest

from database_states import kill_a_writer_mid_write
from research_data.domain.records import LineItemMapping
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.errors import UnknownColumn, UnknownTable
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

from contextlib import closing
from datetime import UTC, datetime

import pytest

from research_data.reports.tables.catalogue import TABLE_NAMES, UnknownReportTable
from research_data.reports.tables.presented import statement_as_presented
from research_data.domain.records import Breakdown, BreakdownMember, Company
from research_data.usecases.collect_company import collect_company
from research_data.usecases.read import read_data
from research_data.usecases.report_tables import read_table, report_data
from research_data.usecases.derivation import save_breakdown

REVENUE_BY_TABLES = {name for name in TABLE_NAMES if name.startswith("revenue_by_")}


def test_a_table_is_read_as_markdown(collected_mini):
    answer = read_table(collected_mini, subject="MINI", table="income_statement")

    assert answer["table"] == "income_statement"
    lines = answer["markdown"].splitlines()
    assert lines[0].startswith("**Income statement (")
    assert "FY2024" in lines[2] and "FY2025" in lines[2]


def test_a_quarter_table_takes_its_quarter_from_the_spec(sqlite_collected_mini):
    quarters = read_data(sqlite_collected_mini, subject="MINI", table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")

    answer = read_table(sqlite_collected_mini, subject="MINI", table=f"quarter_results FY{year}Q{number}")

    assert answer["markdown"].startswith(f"**FY{year} Q{number} results (")


def _row(markdown: str, label: str) -> list[str]:
    [line] = [line for line in markdown.splitlines() if line.startswith(f"| {label} |")]
    return [cell.strip() for cell in line.strip("|").split("|")]


def test_nike_tables_show_its_real_figures_in_their_units(context_nike):
    collect_company(context_nike, subject="NKE", ticker="NKE")

    income = read_table(context_nike, subject="NKE", table="income_statement")["markdown"]
    cash_flow = read_table(context_nike, subject="NKE", table="cash_flow")["markdown"]

    assert _row(income, "Revenue") == ["Revenue", "46,398"]
    assert _row(income, "Gross profit") == ["Gross profit", "19,911"]
    assert _row(income, "Gross margin (gross profit as a share of revenue)")[1] == "42.9%"
    assert _row(cash_flow, "Stock-based compensation") == ["Stock-based compensation", "715"]
    assert _row(cash_flow, "Stock-based compensation (as a share of revenue)")[1] == "1.5%"


def test_a_table_for_a_ticker_that_was_not_collected_is_refused(context_mini):
    with pytest.raises(ValueError, match="MINI has not been collected"):
        read_table(context_mini, subject="MINI", table="income_statement")


@pytest.fixture
def peer_only_database(collected_mini):
    with closing(collected_mini.store("PEER")) as store:
        store.upsert_company(Company("ZED", "0000000002", "Zed", "--12-31"), "peer", datetime(2026, 11, 19, tzinfo=UTC))
    collected_mini.files.save(
        "tickers/PEER/financials.md", "# Financials\n\n<!-- table: income_statement -->\n<!-- end table -->\n")
    return collected_mini


def test_a_database_without_its_subject_is_refused_as_not_collected(peer_only_database):
    with pytest.raises(ValueError, match="^PEER has not been collected$"):
        read_table(peer_only_database, subject="PEER", table="income_statement")


def test_an_unknown_table_is_refused(collected_mini):
    with pytest.raises(UnknownReportTable):
        read_table(collected_mini, subject="MINI", table="nonsense")


def test_reading_a_table_does_not_change_the_database(sqlite_collected_mini):
    path = sqlite_collected_mini.database_path("MINI")
    before = path.read_bytes()

    read_table(sqlite_collected_mini, subject="MINI", table="balance_sheet")

    assert path.read_bytes() == before


def test_every_table_that_needs_no_breakdown_builds_for_a_collected_company(sqlite_collected_mini):
    quarters = read_data(sqlite_collected_mini, subject="MINI", table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")

    for name in TABLE_NAMES:
        if name in REVENUE_BY_TABLES or name.startswith("projection_"):
            continue
        spec = f"{name} FY{year}Q{number}" if name == "quarter_results" else name
        assert read_table(sqlite_collected_mini, subject="MINI", table=spec)["markdown"].startswith("**")


@pytest.mark.parametrize("statement", ["income", "balance"])
def test_a_statement_as_presented_has_rows_and_two_columns_of_figures(collected_mini, statement):
    with closing(collected_mini.read_store("MINI")) as store:
        data = report_data(store, "MINI")

    table = statement_as_presented(statement, data.presented[statement], data.subject.name)

    assert len(table.columns) == 3
    assert table.rows and all(len(row) == 3 for row in table.rows)
    assert all(cell.figure is not None for row in table.rows for cell in row[1:])
    assert all(row.unit for row in data.presented[statement])


def test_the_report_data_labels_each_concept_and_lists_the_subject_apart_from_its_peers(collected_mini):
    with closing(collected_mini.read_store("MINI")) as store:
        data = report_data(store, "MINI")

    assert data.subject.ticker == "MINI"
    assert data.subject.labels["mini:TreasuryBillsCurrent"] == "Treasury bills"
    assert set(data.presented) == {"income", "balance"}
    assert list(data.peers) == []


def test_a_stored_breakdown_that_adds_up_in_no_year_is_refused_with_the_check_to_read(collected_mini):
    with closing(collected_mini.store("MINI")) as store:
        save_breakdown(store, "MINI", Breakdown("segments", "revenue", (BreakdownMember("Widgets", ("mini:Nothing",)),),
                                              None, None))

    with pytest.raises(ValueError, match=(
            "^the segments breakdown is stored but does not add up in any year; read the checks table$")):
        read_table(collected_mini, subject="MINI", table="revenue_by_segment")

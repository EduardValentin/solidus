from contextlib import closing

import pytest

from solidus.kernel.facade import TABLE_NAMES
from solidus.reports.tables.catalogue import UnknownReportTable
from solidus.reports.tables.presented import statement_as_presented
from solidus.kernel.records import Breakdown, BreakdownMember
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.read import read_data
from solidus.collection.usecases.report_tables import read_table, report_data, table_data_of, tables_data_of
from solidus.collection.usecases.derivation import save_breakdown

REVENUE_BY_TABLES = {name for name in TABLE_NAMES if name.startswith("revenue_by_")}


def test_a_table_is_read_as_markdown(collected_mini):
    answer = read_table(collected_mini, company="MINI", table="income_statement")

    assert answer["table"] == "income_statement"
    lines = answer["markdown"].splitlines()
    assert lines[0].startswith("**Income statement (")
    assert "FY2024" in lines[2] and "FY2025" in lines[2]


def test_a_quarter_table_takes_its_quarter_from_the_spec(collected_mini):
    quarters = read_data(collected_mini, table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")

    answer = read_table(collected_mini, company="MINI", table=f"quarter_results FY{year}Q{number}")

    assert answer["markdown"].startswith(f"**FY{year} Q{number} results (")


def test_a_table_is_read_as_data(collected_mini):
    answer = table_data_of(collected_mini, "mini", "income_statement")

    assert answer["name"] == "income_statement"
    assert answer["rows"][0]["figure"] == {"source": "line_item", "name": "revenue"}
    markdown = read_table(collected_mini, company="MINI", table="income_statement")["markdown"]
    assert _row(markdown, "Revenue") == [cell["text"] for cell in answer["rows"][0]["cells"]]


def test_several_tables_are_read_at_once_without_those_that_cannot_be_built(collected_mini):
    answer = tables_data_of(collected_mini, "mini", ["income_statement", "quarter_results FY1990Q1", "cash_flow"])

    assert answer == {name: table_data_of(collected_mini, "MINI", name) for name in ("income_statement", "cash_flow")}


def _row(markdown: str, label: str) -> list[str]:
    [line] = [line for line in markdown.splitlines() if line.startswith(f"| {label} |")]
    return [cell.strip() for cell in line.strip("|").split("|")]


def test_nike_tables_show_its_real_figures_in_their_units(context_nike):
    collect_company(context_nike, ticker="NKE")

    income = read_table(context_nike, company="NKE", table="income_statement")["markdown"]
    cash_flow = read_table(context_nike, company="NKE", table="cash_flow")["markdown"]

    assert _row(income, "Revenue") == ["Revenue", "46,398"]
    assert _row(income, "Gross profit") == ["Gross profit", "19,911"]
    assert _row(income, "Gross margin (gross profit as a share of revenue)")[1] == "42.9%"
    assert _row(cash_flow, "Stock-based compensation") == ["Stock-based compensation", "715"]
    assert _row(cash_flow, "Stock-based compensation (as a share of revenue)")[1] == "1.5%"


def test_a_table_of_a_company_never_collected_is_refused(context_mini):
    with pytest.raises(ValueError, match="MINI has not been collected"):
        read_table(context_mini, company="MINI", table="income_statement")


def test_an_unknown_table_is_refused(collected_mini):
    with pytest.raises(UnknownReportTable):
        read_table(collected_mini, company="MINI", table="nonsense")



def test_every_table_that_needs_no_breakdown_builds_for_a_collected_company(collected_mini):
    quarters = read_data(collected_mini, table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")

    for name in TABLE_NAMES:
        if name in REVENUE_BY_TABLES or name.startswith("projection_"):
            continue
        spec = f"{name} FY{year}Q{number}" if name == "quarter_results" else name
        assert read_table(collected_mini, company="MINI", table=spec)["markdown"].startswith("**")


@pytest.mark.parametrize("statement", ["income", "balance"])
def test_a_statement_as_presented_has_rows_and_two_columns_of_figures(collected_mini, statement):
    with closing(collected_mini.read_store()) as store:
        data = report_data(store, "MINI")

    table = statement_as_presented(statement, data.presented[statement], data.company.name)

    assert len(table.columns) == 3
    assert table.rows and all(len(row) == 3 for row in table.rows)
    assert all(cell.figure is not None for row in table.rows for cell in row[1:])
    assert all(row.unit for row in data.presented[statement])


def test_the_report_data_labels_each_concept_and_lists_the_company_apart_from_its_peers(collected_mini):
    with closing(collected_mini.read_store()) as store:
        data = report_data(store, "MINI")

    assert data.company.ticker == "MINI"
    assert data.company.labels["mini:TreasuryBillsCurrent"] == "Treasury bills"
    assert set(data.presented) == {"income", "balance"}
    assert list(data.peers) == []


def test_a_stored_breakdown_that_adds_up_in_no_year_is_refused_with_the_check_to_read(collected_mini):
    with closing(collected_mini.store()) as store:
        members = (BreakdownMember("Widgets", ("mini:Nothing",)), BreakdownMember("Tools", ("mini:Other",)))
        save_breakdown(store, "MINI", Breakdown("segments", "revenue", members, None, None))
    collect_company(collected_mini, ticker="MINI")

    with pytest.raises(ValueError, match=(
            "^the segments breakdown is stored but does not add up in any year; read the checks table$")):
        read_table(collected_mini, company="MINI", table="revenue_by_segment")

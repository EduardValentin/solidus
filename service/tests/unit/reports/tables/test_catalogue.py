from datetime import date

import pytest

from solidus.kernel.facade import TABLE_NAMES
from solidus.kernel.facade import CompanyData, ReportData
from solidus.reports.tables.catalogue import build_table, UnknownReportTable
from solidus.kernel.records import (
    BreakdownFigure,
    FiledRow,
    InsiderTransaction,
    LineItemValue,
    MetricValue,
    Period,
)

MILLION = 1_000_000.0
YEAR_END = date(2026, 5, 31)
STATEMENTS = {"income": Period(date(2025, 6, 1), YEAR_END), "balance": Period(None, YEAR_END),
              "cash_flow": Period(date(2025, 6, 1), YEAR_END)}


def company(ticker):
    values = [LineItemValue("revenue", "FY", 2026, None, YEAR_END, 10 * MILLION, "resolved", None, ""),
              LineItemValue("revenue", "Q", 2026, 4, YEAR_END, 3 * MILLION, "resolved", None, "")]
    metrics = [MetricValue("gross_margin_pct", "FY", 2026, None, 40.0, ())]
    return CompanyData(ticker, f"{ticker} Inc", values, metrics)


def report_data():
    return ReportData(
        company=company("NKE"),
        peers=[company("LULU")],
        presented={statement: [FiledRow(statement, 1, 1, "us-gaap:Line", "Line", False, period, MILLION, False, "USD")]
                   for statement, period in STATEMENTS.items()},
        breakdown_figures=[BreakdownFigure(name, "Member", 1, 2026, YEAR_END, 10 * MILLION, 100.0, None)
                           for name in ("segments", "regions", "products", "channels")],
        stored_breakdowns={"segments", "regions", "products", "channels"},
        insider_transactions=[InsiderTransaction("Jane Doe", "Director", date(2026, 3, 1), "P", "acquired",
                                                 100.0, 50.0, True)],
    )


def test_every_table_name_builds_from_report_data():
    data = report_data()

    for name in TABLE_NAMES:
        spec = "quarter_results FY2026Q4" if name == "quarter_results" else name
        assert build_table(spec, data).name == name


def test_the_catalogue_lists_the_tables_in_order():
    assert TABLE_NAMES == (
        "income_statement", "balance_sheet", "cash_flow", "returns", "growth", "compound_growth",
        "income_statement_as_presented", "balance_sheet_as_presented", "cash_flow_as_presented",
        "unresolved_line_items", "revenue_by_segment", "revenue_by_region", "revenue_by_product",
        "revenue_by_channel", "cash_spent", "insider_transactions", "quarterly_results", "quarter_results",
        "peer_growth", "peer_margins", "peer_returns",
    )


def test_a_table_built_from_the_catalogue_uses_the_matching_data():
    data = report_data()

    presented = build_table("income_statement_as_presented", data)
    assert presented.title.startswith("Income statement as presented by NKE Inc")
    assert build_table("peer_margins", data).columns[2].startswith("LULU")
    assert build_table("quarter_results FY2026Q4", data).title.startswith("FY2026 Q4 results")


def test_an_unknown_table_is_refused_with_the_names_that_exist():
    with pytest.raises(UnknownReportTable) as refused:
        build_table("no_such_table", report_data())

    assert isinstance(refused.value, ValueError)
    assert "no_such_table" in str(refused.value)
    assert all(name in str(refused.value) for name in TABLE_NAMES)


def test_an_argument_is_required_only_by_the_tables_that_take_one():
    data = report_data()

    with pytest.raises(ValueError, match="quarter_results needs a quarter"):
        build_table("quarter_results", data)
    with pytest.raises(ValueError, match="income_statement takes no argument"):
        build_table("income_statement FY2026Q4", data)
    with pytest.raises(ValueError, match="quarter_results takes one argument"):
        build_table("quarter_results FY2026Q4 FY2025Q4", data)


@pytest.mark.parametrize("name", ["projection_assumptions", "projection_case", "projection_summary"])
def test_a_removed_projection_table_is_refused_with_the_names_that_remain(name):
    with pytest.raises(UnknownReportTable) as refused:
        build_table(name, report_data())

    assert str(refused.value) == f"{name} is not a report table; use one of {', '.join(TABLE_NAMES)}"

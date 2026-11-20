from dataclasses import replace
from datetime import date

import pytest

from research_data.aggregate.not_reported import mark_balance_sheet_absences, quarterly_absences
from research_data.domain.records import CheckResult, Fact, LineItemMapping, LineItemValue, Period

FISCAL_YEAR = 2025
YEAR_END = date(2025, 12, 31)
FIRST_QUARTER_END = date(2026, 3, 31)
SECOND_QUARTER_END = date(2026, 6, 30)
NOT_REPORTED_DETAIL = (
    "no line on the fiscal 2025 balance sheet: every line with an amount is assigned to another line item"
)


def annual(line_item: str, status: str = "unmapped", value: float | None = None,
           expression: str | None = None) -> LineItemValue:
    return LineItemValue(line_item, "FY", FISCAL_YEAR, None, YEAR_END, value, status, expression, "no source found")


def coverage(status: str) -> CheckResult:
    return CheckResult("balance_sheet_coverage", FISCAL_YEAR, status, "")


def quarter(line_item: str, fiscal_quarter: int, end: date) -> LineItemValue:
    return LineItemValue(line_item, "Q", FISCAL_YEAR + 1, fiscal_quarter, end, 10.0, "resolved",
                         "us-gaap:CashAndCashEquivalentsAtCarryingValue", "")


def instant_fact(concept: str, end: date, value: float, form: str = "10-Q") -> Fact:
    return Fact(concept, "USD", Period(None, end), value, "0000000000-26-000002", form, date(2026, 8, 1))


NOT_REPORTED_DEBT = LineItemValue("current_debt", "FY", FISCAL_YEAR, None, YEAR_END, None, "not_reported", None,
                                  NOT_REPORTED_DETAIL)
QUARTERS = [quarter("cash", 1, FIRST_QUARTER_END), quarter("cash", 2, SECOND_QUARTER_END)]


def test_an_unmapped_balance_line_item_is_not_reported_when_coverage_passes():
    unmapped = annual("current_debt", expression="us-gaap:DebtCurrent")
    [marked] = mark_balance_sheet_absences([unmapped], [coverage("pass")])
    assert marked == LineItemValue("current_debt", "FY", FISCAL_YEAR, None, YEAR_END, None, "not_reported", None,
                                   NOT_REPORTED_DETAIL)


@pytest.mark.parametrize("status", ["fail", "not_checked"])
def test_it_stays_unmapped_when_coverage_fails_or_was_not_checked(status):
    unmapped = annual("current_debt")
    assert mark_balance_sheet_absences([unmapped], [coverage(status)]) == [unmapped]
    assert mark_balance_sheet_absences([unmapped], []) == [unmapped]


@pytest.mark.parametrize("line_item", ["revenue", "capex", "total_assets", "total_liabilities"])
def test_income_cash_flow_and_total_line_items_are_left_alone(line_item):
    unmapped = annual(line_item)
    assert mark_balance_sheet_absences([unmapped], [coverage("pass")]) == [unmapped]


def test_a_mismatch_is_left_alone():
    mismatch = annual("current_debt", status="mismatch", expression="us-gaap:DebtCurrent")
    assert mark_balance_sheet_absences([mismatch], [coverage("pass")]) == [mismatch]


def test_a_quarter_inherits_the_mark_when_no_known_tag_has_an_amount():
    facts = [instant_fact("us-gaap:DebtCurrent", FIRST_QUARTER_END, 0.0),
             instant_fact("us-gaap:DebtCurrent", SECOND_QUARTER_END, 500.0, form="8-K")]
    rows = quarterly_absences([NOT_REPORTED_DEBT], QUARTERS, facts, [])
    assert [(r.period_type, r.fiscal_quarter, r.status, r.value, r.expression, r.detail) for r in rows] == [
        ("Q", 1, "not_reported", None, None,
         "not reported on the fiscal 2025 balance sheet, and none of its known tags has an amount on 2026-03-31"),
        ("Q", 2, "not_reported", None, None,
         "not reported on the fiscal 2025 balance sheet, and none of its known tags has an amount on 2026-06-30"),
        ("TTM", 2, "not_reported", None, None,
         "not reported on the fiscal 2025 balance sheet, and none of its known tags has an amount on 2026-06-30"),
    ]


def test_a_quarter_is_unmapped_when_a_known_tag_gains_an_amount():
    facts = [instant_fact("us-gaap:DebtCurrent", SECOND_QUARTER_END, 500.0)]
    rows = quarterly_absences([NOT_REPORTED_DEBT], QUARTERS, facts, [])
    second = next(r for r in rows if r.period_type == "Q" and r.fiscal_quarter == 2)
    assert (second.status, second.value) == ("unmapped", None)
    assert second.detail == "us-gaap:DebtCurrent has an amount on 2026-06-30; the line appeared after fiscal 2025"
    first = next(r for r in rows if r.period_type == "Q" and r.fiscal_quarter == 1)
    assert first.status == "not_reported"


def test_a_tag_of_a_stored_mapping_is_a_known_tag():
    facts = [instant_fact("custom:BankLoans", FIRST_QUARTER_END, 75.0)]
    mappings = [LineItemMapping("current_debt", "custom:BankLoans + us-gaap:DebtCurrent", None, None, "agent"),
                LineItemMapping("cash", "custom:BankLoans", None, None, "agent")]
    rows = quarterly_absences([NOT_REPORTED_DEBT], QUARTERS, facts, mappings)
    assert [r.status for r in rows if r.fiscal_quarter == 1] == ["unmapped"]
    assert quarterly_absences([NOT_REPORTED_DEBT], QUARTERS, facts, mappings[1:])[0].status == "not_reported"


def test_the_trailing_row_repeats_the_latest_quarter():
    rows = quarterly_absences([NOT_REPORTED_DEBT], list(reversed(QUARTERS)), [], [])
    [trailing] = [r for r in rows if r.period_type == "TTM"]
    latest = next(r for r in rows if r.period_type == "Q" and r.period_end == SECOND_QUARTER_END)
    assert trailing == LineItemValue("current_debt", "TTM", latest.fiscal_year, latest.fiscal_quarter,
                                     latest.period_end, None, latest.status, None, latest.detail)


def test_no_quarters_and_no_not_reported_year_give_no_rows():
    assert quarterly_absences([NOT_REPORTED_DEBT], [], [], []) == []
    assert quarterly_absences([annual("current_debt")], QUARTERS, [], []) == []


def annual_of(fiscal_year: int, status: str) -> LineItemValue:
    detail = NOT_REPORTED_DETAIL.replace("2025", str(fiscal_year)) if status == "not_reported" else "no source found"
    return LineItemValue("current_debt", "FY", fiscal_year, None, date(fiscal_year, 12, 31), None, status, None,
                         detail)


def quarter_of(fiscal_year: int, fiscal_quarter: int, end: date) -> LineItemValue:
    return replace(quarter("cash", fiscal_quarter, end), fiscal_year=fiscal_year)


def rows_by_label(rows: list[LineItemValue]) -> dict[tuple[str, int, int], tuple[str, str]]:
    return {(r.period_type, r.fiscal_year, r.fiscal_quarter): (r.status, r.detail) for r in rows}


SPANNING_QUARTERS = [quarter_of(2025, 1, date(2025, 3, 31)), quarter_of(2025, 4, date(2025, 12, 31)),
                     quarter_of(2026, 1, date(2026, 3, 31))]


def absent_on(fiscal_year: int, end: str) -> str:
    return (f"not reported on the fiscal {fiscal_year} balance sheet, "
            f"and none of its known tags has an amount on {end}")


def test_a_quarter_inside_the_latest_year_has_no_row_when_the_previous_year_is_unmapped():
    rows = quarterly_absences([annual_of(2024, "unmapped"), annual_of(2025, "not_reported")],
                              SPANNING_QUARTERS, [], [])
    assert rows_by_label(rows) == {
        ("Q", 2025, 4): ("not_reported", absent_on(2025, "2025-12-31")),
        ("Q", 2026, 1): ("not_reported", absent_on(2025, "2026-03-31")),
        ("TTM", 2026, 1): ("not_reported", absent_on(2025, "2026-03-31")),
    }


def test_a_quarter_inside_the_latest_year_takes_a_not_reported_previous_year():
    rows = quarterly_absences([annual_of(2024, "not_reported"), annual_of(2025, "not_reported")],
                              SPANNING_QUARTERS, [], [])
    assert rows_by_label(rows)[("Q", 2025, 1)] == ("not_reported", absent_on(2024, "2025-03-31"))


def test_a_fourth_quarter_takes_its_own_years_status():
    facts = [instant_fact("us-gaap:DebtCurrent", date(2025, 9, 30), 40.0)]
    quarters = [quarter_of(2025, 3, date(2025, 9, 30)), quarter_of(2025, 4, date(2025, 12, 31))]
    rows = quarterly_absences([annual_of(2024, "not_reported"), annual_of(2025, "unmapped")], quarters, facts, [])
    assert rows_by_label(rows) == {("Q", 2025, 3): (
        "unmapped", "us-gaap:DebtCurrent has an amount on 2025-09-30; the line appeared after fiscal 2024")}


def test_a_quarter_after_the_latest_annual_report_takes_the_latest_years_status():
    annual = [annual_of(2024, "not_reported"), annual_of(2025, "unmapped")]
    assert quarterly_absences(annual, [quarter_of(2026, 1, date(2026, 3, 31))], [], []) == []
    annual = [annual_of(2024, "unmapped"), annual_of(2025, "not_reported")]
    assert [r.period_type for r in quarterly_absences(annual, [quarter_of(2026, 1, date(2026, 3, 31))], [], [])] \
        == ["Q", "TTM"]


def test_a_quarter_before_every_annual_year_end_has_no_row():
    rows = quarterly_absences([annual_of(2025, "not_reported")], [quarter_of(2025, 3, date(2025, 9, 30))], [], [])
    assert rows == []

from dataclasses import replace
from datetime import date

import pytest

from research_data.aggregate.not_reported import (
    apply_declarations,
    mark_balance_sheet_absences,
    quarterly_absences,
    with_absences,
)
from research_data.domain.records import (
    CheckResult,
    Fact,
    FiledRow,
    LineItemMapping,
    LineItemValue,
    NotReportedDeclaration,
    Period,
)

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


def debt_row(period_type: str, fiscal_quarter: int, status: str, value: float | None = None) -> LineItemValue:
    end = {1: FIRST_QUARTER_END, 2: SECOND_QUARTER_END}[fiscal_quarter]
    return LineItemValue("current_debt", period_type, FISCAL_YEAR + 1, fiscal_quarter, end, value, status,
                         "us-gaap:DebtCurrent" if status != "not_reported" else None, "")


def test_a_row_with_a_value_wins_over_an_absence_row_and_one_without_is_replaced():
    valued, empty = debt_row("Q", 1, "resolved", 40.0), debt_row("Q", 2, "unmapped")
    trailing = debt_row("TTM", 2, "unmapped")
    cash = quarter("cash", 2, SECOND_QUARTER_END)
    absences = [debt_row("Q", 1, "not_reported"), debt_row("Q", 2, "not_reported"), debt_row("TTM", 2, "not_reported")]
    assert with_absences([valued, empty, cash, trailing], absences) == [valued, absences[1], cash, absences[2]]


def test_an_absence_row_for_a_period_with_no_row_is_added():
    cash = quarter("cash", 1, FIRST_QUARTER_END)
    absence = debt_row("Q", 1, "not_reported")
    assert with_absences([cash], [absence]) == [cash, absence]
    assert with_absences([cash], []) == [cash]


EVERY_YEAR = NotReportedDeclaration("research_development", None, None)


def unmapped_in(line_item: str, fiscal_year: int = FISCAL_YEAR) -> LineItemValue:
    return LineItemValue(line_item, "FY", fiscal_year, None, date(fiscal_year, 12, 31), None, "unmapped", None,
                         "no source found")


def with_income_row(mini, concept: str, value: float):
    row = FiledRow("income", 98, 1, concept, "Research", False, Period(date(2025, 1, 1), YEAR_END), value)
    return {FISCAL_YEAR: replace(mini, rows={**mini.rows, "income": [*mini.rows["income"], row]})}


def test_a_declared_line_item_with_no_known_tag_on_the_statement_is_not_reported(mini, mini_annual):
    filed = with_income_row(mini, "us-gaap:ResearchAndDevelopmentExpense", 0.0)
    [declared] = apply_declarations([unmapped_in("research_development")], [EVERY_YEAR], filed, mini_annual, [])
    assert declared == LineItemValue(
        "research_development", "FY", FISCAL_YEAR, None, YEAR_END, None, "not_reported", None,
        "declared not reported; no row of the fiscal 2025 income statement carries one of its known tags")


@pytest.mark.parametrize("line_item, mappings, tag", [
    ("selling_general_admin", [], "us-gaap:SellingGeneralAndAdministrativeExpense"),
    ("nonoperating_income",
     [LineItemMapping("nonoperating_income", "us-gaap:InterestIncomeExpenseNonoperatingNet", 2030, None, "agent")],
     "us-gaap:InterestIncomeExpenseNonoperatingNet"),
])
def test_a_declaration_is_refused_for_a_year_whose_statement_carries_a_known_tag(
        mini, mini_annual, line_item, mappings, tag):
    declaration = NotReportedDeclaration(line_item, 2025, 2025)
    [value] = apply_declarations([unmapped_in(line_item)], [declaration], {FISCAL_YEAR: mini}, mini_annual, mappings)
    assert (value.status, value.detail) == (
        "unmapped", f"declared not reported, but the filed income statement has a row tagged {tag}")


def test_a_declaration_needs_a_filed_statement_to_check(mini, mini_annual):
    declarations = [NotReportedDeclaration("capex", None, None), EVERY_YEAR]
    values = [unmapped_in("capex"), unmapped_in("research_development", 2024)]
    capex, research = apply_declarations(values, declarations, {FISCAL_YEAR: mini}, mini_annual, [])
    assert (capex.status, capex.detail) == (
        "unmapped", "declared not reported, but fiscal 2025 has no filed cash_flow statement to check")
    assert (research.status, research.detail) == (
        "unmapped", "declared not reported, but fiscal 2024 has no filed income statement to check")


def test_a_declaration_never_changes_a_line_item_that_has_a_source(mini, mini_annual):
    sourced = [
        replace(unmapped_in("research_development"), status=status, value=5.0,
                expression="us-gaap:ResearchAndDevelopmentExpense", detail="")
        for status in ("resolved", "computed", "mismatch")
    ]
    outside = unmapped_in("research_development", 2024)
    balance = unmapped_in("current_debt")
    values = [*sourced, outside, balance]
    declarations = [NotReportedDeclaration("research_development", 2025, None),
                    NotReportedDeclaration("current_debt", None, None)]
    assert apply_declarations(values, declarations, {FISCAL_YEAR: mini}, mini_annual, []) == values

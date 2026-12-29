from dataclasses import replace
from datetime import date

import pytest

from solidus.figures.filed_statements import FiledStatements
from solidus.figures.metrics import compute_metrics
from solidus.figures.not_reported import (
    apply_declarations,
    mark_balance_sheet_absences,
    quarterly_absences,
    with_absences,
    with_unsourced_balance_sheet_lines,
)
from solidus.kernel.records import (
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
    [marked] = mark_balance_sheet_absences([unmapped], [coverage("pass")], {})
    assert marked == LineItemValue("current_debt", "FY", FISCAL_YEAR, None, YEAR_END, None, "not_reported", None,
                                   NOT_REPORTED_DETAIL)


def test_a_balance_line_item_with_no_value_is_not_reported_when_coverage_passes():
    values = [annual("cash", "resolved", 5.0)]
    marked = with_unsourced_balance_sheet_lines(values, [coverage("pass")])
    assert LineItemValue("other_equity", "FY", FISCAL_YEAR, None, YEAR_END, None, "not_reported", None,
                         NOT_REPORTED_DETAIL) in marked
    assert not any(value.line_item in ("revenue", "total_assets") for value in marked)
    assert values[0] in marked


@pytest.mark.parametrize("checks", [[coverage("fail")], [coverage("not_checked")], []])
def test_a_balance_line_item_with_no_value_gets_none_when_coverage_does_not_pass(checks):
    values = [annual("cash", "resolved", 5.0)]
    assert with_unsourced_balance_sheet_lines(values, checks) == values


@pytest.mark.parametrize("status", ["fail", "not_checked"])
def test_it_stays_unmapped_when_coverage_fails_or_was_not_checked(status):
    unmapped = annual("current_debt")
    assert mark_balance_sheet_absences([unmapped], [coverage(status)], {}) == [unmapped]
    assert mark_balance_sheet_absences([unmapped], [], {}) == [unmapped]


@pytest.mark.parametrize("line_item", ["revenue", "capex", "total_assets", "total_liabilities"])
def test_income_cash_flow_and_total_line_items_are_left_alone(line_item):
    unmapped = annual(line_item)
    assert mark_balance_sheet_absences([unmapped], [coverage("pass")], {}) == [unmapped]


def test_a_mismatch_is_left_alone():
    mismatch = annual("current_debt", status="mismatch", expression="us-gaap:DebtCurrent")
    assert mark_balance_sheet_absences([mismatch], [coverage("pass")], {}) == [mismatch]


CASH = "us-gaap:CashAndCashEquivalentsAtCarryingValue"
SENIOR_NOTES = "us-gaap:SeniorNotes"
ABSENT = ("long_term_debt", "current_debt", "short_term_investments", "goodwill")
OWN_TAG = "custom:LineThatSaysNothing"


def filed_line(label: str, tag: str = OWN_TAG, *, value: float = 500.0, end: date = YEAR_END,
               parent: str = "us-gaap:Liabilities") -> dict[int, FiledStatements]:
    row = FiledRow("balance", 1, 1, tag, label, False, Period(None, end), value, unit="USD")
    return {FISCAL_YEAR: FiledStatements({"balance": [row]}, {"balance": frozenset({tag})}, True,
                                         {"balance": {tag: parent}})}


def statuses(filed: dict[int, FiledStatements], assigned_to: str, expression: str = OWN_TAG) -> dict[str, str]:
    values = [annual(assigned_to, status="resolved", value=500.0, expression=expression),
              *(annual(name) for name in ABSENT)]
    return {v.line_item: v.status for v in mark_balance_sheet_absences(values, [coverage("pass")], filed)
            if v.line_item in ABSENT}


NO_DEBT_PROOF = {"long_term_debt": "unmapped", "current_debt": "unmapped",
                 "short_term_investments": "not_reported", "goodwill": "not_reported"}
NO_INVESTMENT_PROOF = {"long_term_debt": "not_reported", "current_debt": "not_reported",
                       "short_term_investments": "unmapped", "goodwill": "not_reported"}
ALL_ABSENT = dict.fromkeys(ABSENT, "not_reported")


def test_a_debt_line_in_a_catch_all_bucket_keeps_both_debt_line_items_unmapped_and_names_the_line():
    values = [annual("other_liabilities", status="resolved", value=500.0, expression=OWN_TAG),
              *(annual(name) for name in ABSENT)]
    marked = {v.line_item: v for v in mark_balance_sheet_absences(
        values, [coverage("pass")], filed_line("Senior notes due 2031"))}
    detail = ('the line "Senior notes due 2031" is assigned to other_liabilities and reads as debt; '
              "assign it to a debt line item")
    for name in ("long_term_debt", "current_debt"):
        assert (marked[name].status, marked[name].value, marked[name].detail) == ("unmapped", None, detail)
    assert marked["short_term_investments"].status == marked["goodwill"].status == "not_reported"


@pytest.mark.parametrize("label, tag", [
    ("Long-term debt", OWN_TAG), ("LONG-TERM BORROWINGS", OWN_TAG), ("Term loan", OWN_TAG),
    ("Notes payable", OWN_TAG), ("Convertible notes, net", OWN_TAG), ("Revolving credit facility", OWN_TAG),
    ("Borrowings under credit facilities", OWN_TAG), ("Line of credit", OWN_TAG), ("Lines of credit", OWN_TAG),
    ("Commercial paper", OWN_TAG), ("Other", "us-gaap:SeniorNotes"), ("Other", "us-gaap:LineOfCredit"),
    ("Other", "us-gaap:LongTermDebtAndCapitalLeaseObligations"), ("Other", "us-gaap:OtherLoansPayable"),
])
def test_a_line_reads_as_debt_by_its_label_or_by_the_words_of_its_tag(label, tag):
    assert statuses(filed_line(label, tag), "other_liabilities", tag) == NO_DEBT_PROOF


@pytest.mark.parametrize("label, bucket", [
    ("Debt securities", "other_assets"), ("Loans receivable", "other_assets"), ("Senior notes", "other_assets"),
    ("Senior notes", "other_equity"), ("Short-term investments", "other_liabilities"),
    ("Marketable securities", "other_equity"),
])
def test_a_line_in_a_bucket_of_another_side_blocks_nothing(label, bucket):
    assert statuses(filed_line(label), bucket) == ALL_ABSENT


def test_a_debt_line_in_other_liabilities_still_blocks_the_debt_line_items():
    assert statuses(filed_line("Senior notes"), "other_liabilities") == NO_DEBT_PROOF


def test_a_short_term_investment_line_in_other_assets_still_blocks_that_line_item():
    assert statuses(filed_line("Short-term investments"), "other_assets") == NO_INVESTMENT_PROOF


@pytest.mark.parametrize("label, tag", [
    ("Accrued liabilities", "us-gaap:AccruedLiabilitiesCurrent"),
    ("Operating lease liabilities", "us-gaap:OperatingLeaseLiabilityNoncurrent"),
    ("Deferred income taxes and other", "us-gaap:DeferredIncomeTaxLiabilitiesNet"),
])
def test_a_line_that_says_nothing_of_debt_or_investments_blocks_nothing(label, tag):
    assert statuses(filed_line(label, tag), "other_liabilities", tag) == ALL_ABSENT


@pytest.mark.parametrize("label, tag", [
    ("Short-term investments", OWN_TAG), ("Marketable securities", OWN_TAG),
    ("Other", "us-gaap:MarketableSecuritiesCurrent"), ("Other", "custom:ShortTermInvestmentsAtCost"),
])
def test_a_short_term_investment_line_in_a_catch_all_bucket_keeps_that_line_item_unmapped(label, tag):
    values = [annual("other_assets", status="resolved", value=500.0, expression=tag),
              *(annual(name) for name in ABSENT)]
    marked = {v.line_item: v for v in mark_balance_sheet_absences(
        values, [coverage("pass")], filed_line(label, tag))}
    assert {name: marked[name].status for name in ABSENT} == NO_INVESTMENT_PROOF
    assert marked["short_term_investments"].detail == (
        f'the line "{label}" is assigned to other_assets and reads as short-term investments; '
        "assign it to short_term_investments")


@pytest.mark.parametrize("label, tag", [
    ("Long-term marketable securities", OWN_TAG), ("Non-current marketable securities", OWN_TAG),
    ("Marketable securities, noncurrent", OWN_TAG), ("Marketable securities", "us-gaap:MarketableSecuritiesNoncurrent"),
])
def test_an_investment_line_that_says_long_term_blocks_nothing(label, tag):
    assert statuses(filed_line(label, tag), "other_assets", tag) == ALL_ABSENT


def test_a_debt_line_with_no_amount_in_that_year_blocks_nothing():
    assert statuses(filed_line("Senior notes", value=0.0), "other_liabilities") == ALL_ABSENT
    assert statuses(filed_line("Senior notes", end=date(2024, 12, 31)), "other_liabilities") == ALL_ABSENT


def test_a_debt_line_assigned_to_a_debt_line_item_blocks_nothing():
    tag = "us-gaap:LongTermDebtNoncurrent"
    values = [annual("long_term_debt", status="resolved", value=500.0, expression=tag), annual("current_debt")]
    marked = mark_balance_sheet_absences(values, [coverage("pass")], filed_line("Long-term debt", tag))
    assert [v.status for v in marked] == ["resolved", "not_reported"]


def test_a_debt_line_under_a_subtotal_that_a_catch_all_bucket_claims_blocks():
    subtotal = "us-gaap:LiabilitiesNoncurrent"
    filed = filed_line("Senior notes", SENIOR_NOTES, parent=subtotal)
    assert statuses(filed, "other_liabilities", subtotal) == NO_DEBT_PROOF


CASH_2025 = LineItemValue("cash", "FY", FISCAL_YEAR, None, YEAR_END, 60.0, "resolved", CASH, "")
ANNUAL_2025 = [NOT_REPORTED_DEBT, CASH_2025]


def balance_sheet(end: date, amounts: dict[str, float], parents: dict[str, str] | None = None) -> FiledStatements:
    rows = [FiledRow("balance", position, 1, concept, concept, False, Period(None, end), value)
            for position, (concept, value) in enumerate(amounts.items())]
    parents = {concept: "us-gaap:Assets" for concept in amounts} | (parents or {})
    return FiledStatements({"balance": rows}, {"balance": frozenset(amounts)}, True, {"balance": parents})


CASH_ONLY = [balance_sheet(FIRST_QUARTER_END, {CASH: 70.0}), balance_sheet(SECOND_QUARTER_END, {CASH: 80.0})]


def absences(annual_values=ANNUAL_2025, quarters=QUARTERS, *, facts=(), mappings=(), reports=CASH_ONLY):
    return quarterly_absences(annual_values, quarters, facts=facts, mappings=mappings, quarterly_reports=reports)


def proven_absent_on(end: str, fiscal_year: int = FISCAL_YEAR) -> str:
    return (f"not reported on the fiscal {fiscal_year} balance sheet; every line with an amount on the balance "
            f"sheet of {end} is assigned to another line item, and none of its known tags has an amount on that date")


def rows_by_label(rows: list[LineItemValue]) -> dict[tuple[str, int, int], tuple[str, str]]:
    return {(r.period_type, r.fiscal_year, r.fiscal_quarter): (r.status, r.detail) for r in rows}


def test_a_quarter_after_the_latest_annual_report_is_not_reported_when_its_own_balance_sheet_is_assigned():
    facts = [instant_fact("us-gaap:DebtCurrent", FIRST_QUARTER_END, 0.0),
             instant_fact("us-gaap:DebtCurrent", SECOND_QUARTER_END, 500.0, form="8-K")]
    rows = absences(facts=facts)
    assert [(r.period_type, r.fiscal_quarter, r.status, r.value, r.expression, r.detail) for r in rows] == [
        ("Q", 1, "not_reported", None, None, proven_absent_on("2026-03-31")),
        ("Q", 2, "not_reported", None, None, proven_absent_on("2026-06-30")),
        ("TTM", 2, "not_reported", None, None, proven_absent_on("2026-06-30")),
    ]


def test_a_new_line_on_the_quarterly_balance_sheet_leaves_the_quarter_unmapped_and_names_the_line():
    reports = [CASH_ONLY[0], balance_sheet(SECOND_QUARTER_END, {CASH: 580.0, SENIOR_NOTES: 500.0})]
    facts = [instant_fact("us-gaap:DebtCurrent", SECOND_QUARTER_END, 40.0)]
    not_assigned = ("unmapped", "us-gaap:SeniorNotes on the balance sheet of 2026-06-30 is not assigned")
    assert rows_by_label(absences(facts=facts, reports=reports)) == {
        ("Q", 2026, 1): ("not_reported", proven_absent_on("2026-03-31")),
        ("Q", 2026, 2): not_assigned,
        ("TTM", 2026, 2): not_assigned,
    }


GOODWILL = "us-gaap:Goodwill"
GOODWILL_2025 = LineItemValue("goodwill", "FY", FISCAL_YEAR, None, YEAR_END, 30.0, "resolved", GOODWILL, "")
NOTES_NOT_ASSIGNED = ("unmapped", "us-gaap:SeniorNotes on the balance sheet of 2026-03-31 is not assigned")


def with_a_stray_line(report: FiledStatements, concept: str, end: date) -> FiledStatements:
    stray = FiledRow("balance", 99, 1, concept, concept, False, Period(None, end), 30.0)
    return replace(report, rows={"balance": [*report.rows["balance"], stray]},
                   leaves={"balance": report.leaves["balance"] | {concept}},
                   parents={"balance": report.parents["balance"] | {concept: "us-gaap:Assets"}})


@pytest.mark.parametrize("newest_first", [True, False])
def test_a_quarter_is_proved_on_its_own_balance_sheet_in_whatever_order_the_reports_arrive(newest_first):
    first = balance_sheet(FIRST_QUARTER_END, {CASH: 560.0, SENIOR_NOTES: 500.0})
    second = with_a_stray_line(CASH_ONLY[1], GOODWILL, FIRST_QUARTER_END)
    reports = [second, first] if newest_first else [first, second]
    labelled = rows_by_label(absences([*ANNUAL_2025, GOODWILL_2025], reports=reports))
    assert labelled[("Q", 2026, 1)] == NOTES_NOT_ASSIGNED
    assert labelled[("Q", 2026, 2)] == ("not_reported", proven_absent_on("2026-06-30"))


@pytest.mark.parametrize("newest_first", [True, False])
def test_two_reports_with_as_many_lines_on_a_date_give_one_answer_in_either_order(newest_first):
    with_notes = balance_sheet(FIRST_QUARTER_END, {CASH: 560.0, SENIOR_NOTES: 500.0})
    with_goodwill = balance_sheet(FIRST_QUARTER_END, {CASH: 560.0, GOODWILL: 30.0})
    reports = [with_goodwill, with_notes] if newest_first else [with_notes, with_goodwill]
    labelled = rows_by_label(absences([*ANNUAL_2025, GOODWILL_2025], QUARTERS[:1], reports=reports))
    assert labelled[("Q", 2026, 1)] == NOTES_NOT_ASSIGNED


def test_a_line_with_no_amount_on_the_quarter_end_needs_no_assignment():
    reports = [balance_sheet(FIRST_QUARTER_END, {CASH: 70.0, SENIOR_NOTES: 0.0})]
    [first, _] = absences(quarters=QUARTERS[:1], reports=reports)
    assert first.status == "not_reported"


def test_a_line_under_a_subtotal_the_latest_year_assigns_is_assigned():
    subtotal = "us-gaap:OtherLiabilitiesNoncurrent"
    other = LineItemValue("other_liabilities", "FY", FISCAL_YEAR, None, YEAR_END, 5.0, "resolved", subtotal, "")
    reports = [balance_sheet(FIRST_QUARTER_END, {CASH: 70.0, "us-gaap:DeferredRentCreditNoncurrent": 6.0},
                             parents={"us-gaap:DeferredRentCreditNoncurrent": subtotal})]
    [first, _] = absences([*ANNUAL_2025, other], QUARTERS[:1], reports=reports)
    assert first.status == "not_reported"
    [first, _] = absences(ANNUAL_2025, QUARTERS[:1], reports=reports)
    assert first.detail == "us-gaap:DeferredRentCreditNoncurrent on the balance sheet of 2026-03-31 is not assigned"


def test_a_debt_line_a_catch_all_bucket_claims_on_the_quarterly_balance_sheet_keeps_debt_unmapped():
    subtotal = "us-gaap:LiabilitiesNoncurrent"
    other = LineItemValue("other_liabilities", "FY", FISCAL_YEAR, None, YEAR_END, 5.0, "resolved", subtotal, "")
    goodwill = replace(NOT_REPORTED_DEBT, line_item="goodwill")
    reports = [balance_sheet(FIRST_QUARTER_END, {CASH: 570.0, SENIOR_NOTES: 500.0}, parents={SENIOR_NOTES: subtotal})]
    rows = absences([*ANNUAL_2025, goodwill, other], QUARTERS[:1], reports=reports)
    assert {(r.line_item, r.period_type): (r.status, r.detail) for r in rows if r.line_item == "current_debt"} == {
        ("current_debt", period_type): (
            "unmapped", 'the line "us-gaap:SeniorNotes" is assigned to other_liabilities and reads as debt; '
                        "assign it to a debt line item")
        for period_type in ("Q", "TTM")}
    assert {r.status for r in rows if r.line_item == "goodwill"} == {"not_reported"}


def test_a_quarter_with_no_filed_balance_sheet_to_check_is_unmapped():
    without_calculation = replace(CASH_ONLY[1], has_calculation=False)
    for reports in ([CASH_ONLY[0]], [CASH_ONLY[0], without_calculation]):
        labelled = rows_by_label(absences(reports=reports))
        assert labelled[("Q", 2026, 1)][0] == "not_reported"
        assert labelled[("Q", 2026, 2)] == labelled[("TTM", 2026, 2)] == (
            "unmapped", "no filed balance sheet for 2026-06-30 to check")


def test_a_quarter_is_unmapped_when_a_known_tag_gains_an_amount():
    facts = [instant_fact("us-gaap:DebtCurrent", SECOND_QUARTER_END, 500.0)]
    labelled = rows_by_label(absences(facts=facts))
    assert labelled[("Q", 2026, 2)] == (
        "unmapped", "us-gaap:DebtCurrent has an amount on 2026-06-30; the line appeared after fiscal 2025")
    assert labelled[("Q", 2026, 1)][0] == "not_reported"


def test_a_tag_of_a_stored_mapping_is_a_known_tag():
    facts = [instant_fact("custom:BankLoans", FIRST_QUARTER_END, 75.0)]
    mappings = [LineItemMapping("current_debt", "custom:BankLoans + us-gaap:DebtCurrent", None, None, "agent"),
                LineItemMapping("cash", "custom:BankLoans", None, None, "agent")]
    assert [r.status for r in absences(facts=facts, mappings=mappings) if r.fiscal_quarter == 1] == ["unmapped"]
    assert absences(facts=facts, mappings=mappings[1:])[0].status == "not_reported"


def test_the_trailing_row_repeats_the_latest_quarter():
    rows = absences(quarters=list(reversed(QUARTERS)))
    [trailing] = [r for r in rows if r.period_type == "TTM"]
    latest = next(r for r in rows if r.period_type == "Q" and r.period_end == SECOND_QUARTER_END)
    assert trailing == LineItemValue("current_debt", "TTM", latest.fiscal_year, latest.fiscal_quarter,
                                     latest.period_end, None, latest.status, None, latest.detail)


def test_no_quarters_and_no_not_reported_year_give_no_rows():
    assert absences(quarters=[]) == []
    assert absences([annual("current_debt"), CASH_2025]) == []


def annual_of(fiscal_year: int, status: str) -> LineItemValue:
    detail = NOT_REPORTED_DETAIL.replace("2025", str(fiscal_year)) if status == "not_reported" else "no source found"
    return LineItemValue("current_debt", "FY", fiscal_year, None, date(fiscal_year, 12, 31), None, status, None,
                         detail)


def quarter_of(fiscal_year: int, fiscal_quarter: int, end: date) -> LineItemValue:
    return replace(quarter("cash", fiscal_quarter, end), fiscal_year=fiscal_year)


QUARTERS_OF_2025 = [quarter_of(2025, 1, date(2025, 3, 31)), quarter_of(2025, 2, date(2025, 6, 30)),
                    quarter_of(2025, 3, date(2025, 9, 30)), quarter_of(2025, 4, date(2025, 12, 31))]


def test_a_fourth_quarter_repeats_the_mark_of_its_own_year():
    annual_rows = [annual_of(2024, "not_reported"), annual_of(2025, "unmapped")]
    quarters = [quarter_of(2024, 4, date(2024, 12, 31)), *QUARTERS_OF_2025]
    facts = [instant_fact("us-gaap:DebtCurrent", date(2024, 12, 31), 40.0, form="10-K")]
    [fourth] = absences(annual_rows, quarters, facts=facts, reports=[])
    assert fourth == replace(annual_rows[0], period_type="Q", fiscal_quarter=4)


def test_the_first_three_quarters_of_a_year_with_an_annual_report_have_no_row():
    annual_rows = [annual_of(2024, "not_reported"), annual_of(2025, "not_reported")]
    mark = ("not_reported", NOT_REPORTED_DETAIL)
    assert rows_by_label(absences(annual_rows, QUARTERS_OF_2025, reports=[])) == {
        ("Q", 2025, 4): mark, ("TTM", 2025, 4): mark}


def test_a_quarter_after_the_latest_annual_report_has_no_row_unless_the_latest_year_is_marked():
    first_of_2026 = [quarter_of(2026, 1, FIRST_QUARTER_END)]
    assert absences([annual_of(2024, "not_reported"), annual_of(2025, "unmapped"), CASH_2025], first_of_2026) == []
    marked = absences([annual_of(2024, "unmapped"), annual_of(2025, "not_reported"), CASH_2025], first_of_2026)
    assert [(r.period_type, r.status) for r in marked] == [("Q", "not_reported"), ("TTM", "not_reported")]


def test_a_quarter_before_every_annual_year_end_has_no_row():
    assert absences([annual_of(2025, "not_reported")], [quarter_of(2025, 3, date(2025, 9, 30))]) == []


def test_new_debt_under_an_unknown_tag_leaves_quarterly_and_trailing_net_debt_empty():
    annual_rows = [CASH_2025, *(replace(NOT_REPORTED_DEBT, line_item=name)
                                for name in ("long_term_debt", "current_debt", "short_term_investments"))]
    cash = LineItemValue("cash", "Q", 2026, 1, FIRST_QUARTER_END, 560.0, "resolved", CASH, "")
    found = [cash, replace(cash, period_type="TTM")]

    def net_debt(report: FiledStatements) -> dict[str, tuple[float | None, tuple[str, ...]]]:
        marks = quarterly_absences(annual_rows, found, facts=[], mappings=[], quarterly_reports=[report])
        return {m.period_type: (m.value, m.inputs_not_reported)
                for m in compute_metrics(with_absences(found, marks)) if m.metric == "net_debt"}

    with_notes = balance_sheet(FIRST_QUARTER_END, {CASH: 560.0, SENIOR_NOTES: 500.0})
    assert net_debt(with_notes) == {"Q": (None, ()), "TTM": (None, ())}
    marks = quarterly_absences(annual_rows, found, facts=[], mappings=[], quarterly_reports=[with_notes])
    assert {(m.status, m.detail) for m in marks if m.line_item == "long_term_debt"} == {
        ("unmapped", "us-gaap:SeniorNotes on the balance sheet of 2026-03-31 is not assigned")}

    zeroed = ("long_term_debt", "current_debt", "short_term_investments")
    without_notes = balance_sheet(FIRST_QUARTER_END, {CASH: 560.0})
    assert net_debt(without_notes) == {"Q": (-560.0, zeroed), "TTM": (-560.0, zeroed)}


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


@pytest.mark.parametrize("tag,expected", [
    ("us-gaap:RestrictedCash", "not_reported"), ("ex:Unassigned", "unmapped"),
])
def test_only_a_complete_current_asset_subtotal_can_establish_absence_despite_other_gaps(tag, expected):
    sheet = filed_line("Asset", tag, parent="us-gaap:AssetsCurrent")
    sheet[FISCAL_YEAR].rows["balance"].append(
        FiledRow("balance", 2, 1, "us-gaap:AssetsCurrent", "Current assets", True, Period(None, YEAR_END), 500, unit="USD"))

    [result] = mark_balance_sheet_absences([annual("short_term_investments")], [coverage("fail")], sheet)

    assert result.status == expected

from dataclasses import replace
from datetime import date

from research_data.aggregate.annual import AnnualFacts
from research_data.aggregate.annual_values import AnnualValues
from research_data.aggregate.checks import (
    BalanceYear, IdentityArithmetic, IdentityTerm, ProposedSource, apply_check_failures, conflicting_claims, first_disagreement,
    identity_arithmetic, run_checks,
)
from research_data.aggregate.filed_statements import FiledStatements
from research_data.aggregate.mapping import resolve
from research_data.domain.line_items import IDENTITIES
from research_data.domain.records import CheckResult, FiledRow, LineItemMapping, LineItemValue, Period


def check(checks: list[CheckResult], name: str, fiscal_year: int) -> CheckResult:
    [result] = [c for c in checks if c.name == name and c.fiscal_year == fiscal_year]
    return result


def one(values: list[LineItemValue], line_item: str, fiscal_year: int) -> LineItemValue:
    [item] = [v for v in values if v.line_item == line_item and v.fiscal_year == fiscal_year]
    return item


def replace_value(values: list[LineItemValue], line_item: str, fiscal_year: int,
                  new_value: float) -> list[LineItemValue]:
    return [
        replace(v, value=new_value) if (v.line_item, v.fiscal_year) == (line_item, fiscal_year) else v
        for v in values
    ]


def with_fact(annual: AnnualFacts, concept: str, fiscal_year: int, value: float) -> AnnualFacts:
    facts = [
        replace(fact, value=value) if (fact.concept, year) == (concept, fiscal_year) else fact
        for year, fact in annual._labelled
    ]
    return AnnualFacts(facts, years=len(annual.fiscal_years))


def claim(line_item: str, expression: str, status: str = "resolved") -> LineItemValue:
    return LineItemValue(line_item, "FY", 2025, None, date(2025, 12, 31), 1.0, status, expression, "")


FISCAL_2025_END = Period(None, date(2025, 12, 31))
EQUITY_LEAVES = frozenset({"us-gaap:RetainedEarningsAccumulatedDeficit", "us-gaap:AdditionalPaidInCapital"})


def equity_subtotal_filing() -> dict[int, FiledStatements]:
    parents = {
        "us-gaap:RetainedEarningsAccumulatedDeficit": "us-gaap:StockholdersEquity",
        "us-gaap:AdditionalPaidInCapital": "us-gaap:StockholdersEquity",
        "us-gaap:StockholdersEquity": "us-gaap:LiabilitiesAndStockholdersEquity",
    }
    rows = [FiledRow("balance", position, 1, leaf, leaf, False, FISCAL_2025_END, 100.0)
            for position, leaf in enumerate(sorted(EQUITY_LEAVES))]
    return {2025: FiledStatements({"balance": rows}, {"balance": EQUITY_LEAVES}, True, {"balance": parents})}


def mini_with_leaf(mini: FiledStatements, concept: str, value: float | None) -> dict[int, FiledStatements]:
    rows = mini.rows["balance"]
    if value is not None:
        rows = [*rows, FiledRow("balance", 99, 1, concept, concept, False, FISCAL_2025_END, value)]
    parents = {**mini.parents["balance"], concept: "us-gaap:LiabilitiesAndStockholdersEquity"}
    return {2025: replace(
        mini,
        rows={**mini.rows, "balance": rows},
        leaves={**mini.leaves, "balance": mini.leaves["balance"] | {concept}},
        parents={**mini.parents, "balance": parents},
    )}


def test_an_unclaimed_balance_sheet_line_is_named(mini_values, mini_annual, mini_filed):
    coverage = check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed)),
                     "balance_sheet_coverage", 2025)
    assert coverage.status == "fail" and "mini:TreasuryBillsCurrent" in coverage.detail


def test_coverage_passes_once_every_leaf_is_assigned(mini_values_fully_mapped, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values_fully_mapped, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "balance_sheet_coverage", 2025).status == "pass"


def test_income_bridge_catches_a_wrong_operating_income(mini_values_with_operating_income, mini_annual, mini_filed):
    wrong = replace_value(mini_values_with_operating_income, "operating_income", 2025, 400.0)
    checks = run_checks(values=wrong, annual_values=AnnualValues(mini_annual, mini_filed))
    assert check(checks, "income_bridge", 2025).status == "fail"


def test_bridge_is_not_checked_when_a_part_is_missing(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "income_bridge", 2025).status == "not_checked"


def test_stored_value_must_agree_with_the_latest_report_showing_the_period(mini_values, mini_annual, mini_filed):
    drifted = with_fact(mini_annual, "us-gaap:Revenues", 2025, 999.0)
    checks = run_checks(values=mini_values, annual_values=AnnualValues(drifted, mini_filed))
    assert check(checks, "value_agreement:revenue", 2025).status == "fail"
    assert one(apply_check_failures(mini_values, checks), "revenue", 2025).status == "mismatch"


def test_a_filing_without_calculation_data_is_not_checked_and_does_not_crash(mini_values, mini_annual, mini_filed_without_calculation):
    checks = run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed_without_calculation))
    assert check(checks, "balance_sheet_coverage", 2025).status == "not_checked"


def test_an_unclassified_statement_is_not_checked(mini_values, mini_annual):
    unclassified = {2025: FiledStatements({}, {}, False)}
    checks = run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, unclassified))
    assert check(checks, "balance_sheet_coverage", 2025).status == "not_checked"


def test_unassigned_detail_lists_the_uncovered_leaf(mini_values, mini_annual, mini_filed):
    coverage = check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed)),
                     "balance_sheet_coverage", 2025)
    assert coverage.detail == "unassigned: mini:TreasuryBillsCurrent"


def test_coverage_is_not_checked_for_a_year_without_a_filing(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "balance_sheet_coverage", 2024).status == "not_checked"


def test_a_leaf_covered_through_its_subtotal_counts_as_assigned(mini_annual):
    checks = run_checks(values=[claim("book_equity", "us-gaap:StockholdersEquity")],
                        annual_values=AnnualValues(mini_annual, equity_subtotal_filing()))
    coverage = check(checks, "balance_sheet_coverage", 2025)
    assert (coverage.status, coverage.detail) == ("pass", "")


def test_a_leaf_claimed_directly_and_through_its_subtotal_is_assigned_twice(mini_annual):
    values = [claim("book_equity", "us-gaap:StockholdersEquity"),
              claim("other_equity", "us-gaap:RetainedEarningsAccumulatedDeficit")]
    coverage = check(run_checks(values=values, annual_values=AnnualValues(mini_annual, equity_subtotal_filing())),
                     "balance_sheet_coverage", 2025)
    assert coverage.status == "fail"
    assert coverage.detail == "assigned twice: us-gaap:RetainedEarningsAccumulatedDeficit (book_equity, other_equity)"


def test_a_total_line_item_never_claims_a_leaf(mini_annual):
    values = [claim("book_equity", "us-gaap:StockholdersEquity"),
              claim("total_liabilities_and_equity", "us-gaap:LiabilitiesAndStockholdersEquity")]
    coverage = check(run_checks(values=values, annual_values=AnnualValues(mini_annual, equity_subtotal_filing())),
                     "balance_sheet_coverage", 2025)
    assert coverage.status == "pass"


def test_only_a_found_value_claims_a_leaf(mini_annual):
    values = [claim("book_equity", "us-gaap:StockholdersEquity", status="mismatch")]
    coverage = check(run_checks(values=values, annual_values=AnnualValues(mini_annual, equity_subtotal_filing())),
                     "balance_sheet_coverage", 2025)
    assert coverage.detail == ("unassigned: us-gaap:AdditionalPaidInCapital, "
                               "us-gaap:RetainedEarningsAccumulatedDeficit")


def test_income_bridge_passes_with_the_correct_operating_income(mini_values_with_operating_income, mini_annual, mini_filed):
    checks = run_checks(values=mini_values_with_operating_income, annual_values=AnnualValues(mini_annual, mini_filed))
    assert check(checks, "income_bridge", 2025).status == "pass"


def test_income_bridge_failure_names_both_figures(mini_values_with_operating_income, mini_annual, mini_filed):
    wrong = replace_value(mini_values_with_operating_income, "operating_income", 2025, 400.0)
    bridge = check(run_checks(values=wrong, annual_values=AnnualValues(mini_annual, mini_filed)), "income_bridge", 2025)
    assert bridge.detail == "pretax_income 160.0 vs 410.0"


def test_gross_profit_bridge_passes_and_fails(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "gross_profit_bridge", 2025).status == "pass"
    wrong = replace_value(mini_values, "cost_of_revenue", 2025, 500.0)
    assert check(run_checks(values=wrong, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "gross_profit_bridge", 2025).status == "fail"


def test_balance_sheet_foots_passes_and_fails(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "balance_sheet_foots", 2025).status == "pass"
    wrong = replace_value(mini_values, "total_assets", 2025, 1100.0)
    assert check(run_checks(values=wrong, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "balance_sheet_foots", 2025).status == "fail"


def test_an_identity_holds_within_a_tenth_of_a_percent_of_the_total(mini_values, mini_annual, mini_filed):
    def bridge(revenue: float) -> str:
        values = replace_value(replace_value(mini_values, "gross_profit", 2025, 1000.0), "revenue", 2025, revenue)
        values = replace_value(values, "cost_of_revenue", 2025, 1000.0)
        return check(run_checks(values=values, annual_values=AnnualValues(mini_annual, mini_filed)),
                     "gross_profit_bridge", 2025).status

    assert bridge(2001.0) == "pass"
    assert bridge(2001.5) == "fail"


def test_a_zero_total_needs_an_exact_match(mini_values, mini_annual, mini_filed):
    def foots(total_liabilities_and_equity: float) -> str:
        values = replace_value(mini_values, "total_assets", 2025, 0.0)
        values = replace_value(values, "total_liabilities_and_equity", 2025, total_liabilities_and_equity)
        return check(run_checks(values=values, annual_values=AnnualValues(mini_annual, mini_filed)),
                     "balance_sheet_foots", 2025).status

    assert foots(0.0) == "pass"
    assert foots(0.01) == "fail"


def test_value_agreement_passes_per_year_without_per_item_rows(mini_values, mini_annual, mini_filed):
    checks = run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed))
    assert check(checks, "value_agreement", 2025).status == "pass"
    assert not [c for c in checks if c.name.startswith("value_agreement:")]


def test_value_agreement_failure_names_the_item_and_both_figures(mini_values, mini_annual, mini_filed):
    drifted = with_fact(mini_annual, "us-gaap:Revenues", 2025, 999.0)
    checks = run_checks(values=mini_values, annual_values=AnnualValues(drifted, mini_filed))
    assert check(checks, "value_agreement", 2025) == CheckResult("value_agreement", 2025, "fail", "revenue")
    assert check(checks, "value_agreement:revenue", 2025).detail == "us-gaap:Revenues: stored 999.0, filed 1000.0"


def test_a_comparative_year_is_checked_against_a_later_report(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "value_agreement", 2024).status == "pass"
    drifted = with_fact(mini_annual, "us-gaap:Revenues", 2024, 499.0)
    checks = run_checks(values=mini_values, annual_values=AnnualValues(drifted, mini_filed))
    assert check(checks, "value_agreement:revenue", 2024).detail == "us-gaap:Revenues: stored 499.0, filed 500.0"


def test_value_agreement_is_not_checked_when_no_report_shows_the_period(mini_values, mini_annual):
    checks = run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, {}))
    assert check(checks, "value_agreement", 2025).status == "not_checked"


def test_checks_cover_every_year_in_year_then_name_order(mini_values, mini_annual, mini_filed):
    checks = run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed))
    assert [(c.fiscal_year, c.name) for c in checks] == [
        (year, name) for year in (2024, 2025) for name in (
            "balance_sheet_coverage", "balance_sheet_foots", "gross_profit_bridge",
            "income_bridge", "value_agreement")]


def test_a_failure_turns_only_that_item_and_year_into_a_mismatch(mini_values, mini_annual, mini_filed):
    drifted = with_fact(mini_annual, "us-gaap:Revenues", 2025, 999.0)
    checks = run_checks(values=mini_values, annual_values=AnnualValues(drifted, mini_filed))
    applied = apply_check_failures(mini_values, checks)
    revenue = one(applied, "revenue", 2025)
    assert (revenue.status, revenue.value, revenue.detail) == (
        "mismatch", None, "us-gaap:Revenues: stored 999.0, filed 1000.0")
    untouched = [v for v in applied if (v.line_item, v.fiscal_year) != ("revenue", 2025)]
    assert untouched == [v for v in mini_values if (v.line_item, v.fiscal_year) != ("revenue", 2025)]


def test_a_leaf_without_a_filed_amount_is_not_counted(mini_values_fully_mapped, mini_annual, mini):
    filed = mini_with_leaf(mini, "us-gaap:CommitmentsAndContingencies", None)
    coverage = check(run_checks(values=mini_values_fully_mapped, annual_values=AnnualValues(mini_annual, filed)),
                     "balance_sheet_coverage", 2025)
    assert (coverage.status, coverage.detail) == ("pass", "")


def test_a_leaf_filed_at_zero_is_not_counted(mini_values_fully_mapped, mini_annual, mini):
    filed = mini_with_leaf(mini, "us-gaap:TemporaryEquityCarryingAmountAttributableToParent", 0.0)
    coverage = check(run_checks(values=mini_values_fully_mapped, annual_values=AnnualValues(mini_annual, filed)),
                     "balance_sheet_coverage", 2025)
    assert (coverage.status, coverage.detail) == ("pass", "")


def test_coverage_is_not_checked_when_no_leaf_has_an_amount(mini_annual):
    filing = equity_subtotal_filing()[2025]
    empty = {2025: replace(filing, rows={"balance": []})}
    checks = run_checks(values=[claim("book_equity", "us-gaap:StockholdersEquity")],
                        annual_values=AnnualValues(mini_annual, empty))
    assert check(checks, "balance_sheet_coverage", 2025).status == "not_checked"


def test_an_item_failing_on_several_concepts_lists_each_in_expression_order(
        mini_values_with_operating_income, mini_annual, mini_filed):
    drifted = with_fact(mini_annual, "us-gaap:GrossProfit", 2025, 401.0)
    drifted = with_fact(drifted, "us-gaap:SellingGeneralAndAdministrativeExpense", 2025, 251.0)
    checks = run_checks(values=mini_values_with_operating_income, annual_values=AnnualValues(drifted, mini_filed))
    assert check(checks, "value_agreement:operating_income", 2025).detail == (
        "us-gaap:GrossProfit: stored 401.0, filed 400.0; "
        "us-gaap:SellingGeneralAndAdministrativeExpense: stored 251.0, filed 250.0")


def test_a_value_taken_from_the_notes_is_not_compared_with_the_statement(mini_values, mini_annual, mini_filed):
    from_notes = LineItemValue("interest_expense", "FY", 2025, None, date(2025, 12, 31), 12.0, "resolved",
                               "us-gaap:InterestExpense", "from the notes, not shown on the income statement")
    facts = [fact for _, fact in mini_annual._labelled]
    notes_fact = replace(facts[0], concept="us-gaap:InterestExpense", value=99.0)
    annual = AnnualFacts([*facts, notes_fact], years=10)
    checks = run_checks(values=[*mini_values, from_notes], annual_values=AnnualValues(annual, mini_filed))
    assert check(checks, "value_agreement", 2025).status == "pass"
    assert not [c for c in checks if c.name == "value_agreement:interest_expense"]


def test_a_stray_equity_instant_after_the_year_end_changes_nothing(mini_annual_facts, mini_filed, mini_values,
                                                                   mini_annual):
    from research_data.aggregate.mapping import resolve
    from research_data.domain.records import Fact

    stray = Fact("us-gaap:StockholdersEquity", "USD", Period(None, date(2026, 1, 1)), 999.0,
                 "0000000000-26-000001", "10-K", date(2026, 2, 15))
    annual = AnnualFacts([*mini_annual_facts, stray], years=10)
    values = resolve(annual_values=AnnualValues(annual, mini_filed), stored=[])
    assert annual.period_end(2025) == date(2025, 12, 31)
    assert (one(values, "book_equity", 2025).value, one(values, "book_equity", 2025).status) == (500.0, "resolved")
    checks = run_checks(values=values, annual_values=AnnualValues(annual, mini_filed))
    before = run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed))
    assert [(c.name, c.status) for c in checks if c.fiscal_year == 2025] == [
        (c.name, c.status) for c in before if c.fiscal_year == 2025]
    assert check(checks, "value_agreement", 2025).status == "pass"


def test_value_agreement_names_statements_with_found_items_but_nothing_compared(mini_values, mini_annual, mini):
    filed = {2025: replace(mini, rows={"balance": mini.rows["balance"]})}
    agreement = check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, filed)),
                      "value_agreement", 2025)
    assert (agreement.status, agreement.detail) == ("pass", "not compared: income")


def test_value_agreement_detail_is_empty_when_every_statement_was_compared(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual_values=AnnualValues(mini_annual, mini_filed)),
                 "value_agreement", 2025).detail == ""


def test_coverage_passes_when_an_own_tag_line_is_assigned(annual_without_treasury_bills, mini_filed):
    annual_values = AnnualValues(annual_without_treasury_bills, mini_filed)
    stored = [LineItemMapping("short_term_investments", "mini:TreasuryBillsCurrent", None, None, "agent")]
    values = resolve(annual_values=annual_values, stored=stored)
    checks = run_checks(values=values, annual_values=annual_values)
    assert check(checks, "balance_sheet_coverage", 2025).status == "pass"
    assert check(checks, "value_agreement", 2025).status == "pass"
    assert not [c for c in checks if c.name == "value_agreement:short_term_investments"]


GROSS_PROFIT_BRIDGE = next(identity for identity in IDENTITIES if identity.name == "gross_profit_bridge")


def test_identity_arithmetic_returns_the_total_and_each_signed_part_with_the_computed_sum():
    figures = {"gross_profit": 60.0, "revenue": 100.0, "cost_of_revenue": 30.0}
    arithmetic = identity_arithmetic(GROSS_PROFIT_BRIDGE, figures)
    assert arithmetic == IdentityArithmetic("gross_profit", 60.0, (IdentityTerm("revenue", 1, 100.0), IdentityTerm("cost_of_revenue", -1, 30.0)),
                                            70.0)


def test_identity_arithmetic_is_none_when_a_participant_has_no_figure():
    assert identity_arithmetic(GROSS_PROFIT_BRIDGE, {"gross_profit": 60.0, "revenue": 100.0}) is None


def test_the_first_disagreeing_tag_is_returned_with_both_values_in_tag_order():
    stored = {"a": 10.0, "b": 20.0, "c": 30.0}
    filed = {"a": 10.2, "b": 25.0, "c": 99.0}
    found = first_disagreement(["a", "b", "c"], stored, filed)
    assert (found.concept, found.stored, found.filed) == ("b", 20.0, 25.0)


def test_no_disagreement_is_found_when_values_are_missing_or_within_the_tolerance():
    assert first_disagreement(["a", "b", "c"], {"a": 10.0, "b": 20.0}, {"a": 10.4, "c": 5.0}) is None


def test_two_line_items_claiming_one_balance_sheet_path_are_returned_as_pairs():
    statements = equity_subtotal_filing()[2025]
    year = BalanceYear(2025, statements, date(2025, 12, 31))
    values = [claim("book_equity", "us-gaap:StockholdersEquity"),
              claim("other_equity", "us-gaap:RetainedEarningsAccumulatedDeficit")]
    concepts = ["us-gaap:RetainedEarningsAccumulatedDeficit", "us-gaap:AdditionalPaidInCapital"]
    assert conflicting_claims(ProposedSource("other_equity", concepts), [year], values) == [
        ("us-gaap:RetainedEarningsAccumulatedDeficit", "book_equity")]


def test_a_balance_sheet_path_claimed_only_by_the_proposed_line_item_conflicts_with_nothing():
    year = BalanceYear(2025, equity_subtotal_filing()[2025], date(2025, 12, 31))
    values = [claim("other_equity", "us-gaap:RetainedEarningsAccumulatedDeficit")]
    assert conflicting_claims(
        ProposedSource("other_equity", ["us-gaap:RetainedEarningsAccumulatedDeficit"]), [year], values) == []

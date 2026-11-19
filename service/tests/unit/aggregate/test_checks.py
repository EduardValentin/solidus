from dataclasses import replace
from datetime import date

from research_data.aggregate.annual import AnnualFacts
from research_data.aggregate.checks import apply_check_failures, run_checks
from research_data.aggregate.filed_statements import FiledStatements
from research_data.domain.records import CheckResult, LineItemValue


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


EQUITY_LEAVES = frozenset({"us-gaap:RetainedEarningsAccumulatedDeficit", "us-gaap:AdditionalPaidInCapital"})


def equity_subtotal_filing() -> dict[int, FiledStatements]:
    parents = {
        "us-gaap:RetainedEarningsAccumulatedDeficit": "us-gaap:StockholdersEquity",
        "us-gaap:AdditionalPaidInCapital": "us-gaap:StockholdersEquity",
        "us-gaap:StockholdersEquity": "us-gaap:LiabilitiesAndStockholdersEquity",
    }
    return {2025: FiledStatements({"balance": []}, {"balance": EQUITY_LEAVES}, True, {"balance": parents})}


def test_an_unclaimed_balance_sheet_line_is_named(mini_values, mini_annual, mini_filed):
    coverage = check(run_checks(values=mini_values, annual=mini_annual, filed=mini_filed),
                     "balance_sheet_coverage", 2025)
    assert coverage.status == "fail" and "mini:TreasuryBillsCurrent" in coverage.detail


def test_coverage_passes_once_every_leaf_is_assigned(mini_values_fully_mapped, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values_fully_mapped, annual=mini_annual, filed=mini_filed),
                 "balance_sheet_coverage", 2025).status == "pass"


def test_income_bridge_catches_a_wrong_operating_income(mini_values_with_operating_income, mini_annual, mini_filed):
    wrong = replace_value(mini_values_with_operating_income, "operating_income", 2025, 400.0)
    assert check(run_checks(values=wrong, annual=mini_annual, filed=mini_filed), "income_bridge", 2025).status == "fail"


def test_bridge_is_not_checked_when_a_part_is_missing(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual=mini_annual, filed=mini_filed),
                 "income_bridge", 2025).status == "not_checked"


def test_stored_value_must_agree_with_the_latest_report_showing_the_period(mini_values, mini_annual, mini_filed):
    drifted = with_fact(mini_annual, "us-gaap:Revenues", 2025, 999.0)
    checks = run_checks(values=mini_values, annual=drifted, filed=mini_filed)
    assert check(checks, "value_agreement:revenue", 2025).status == "fail"
    assert one(apply_check_failures(mini_values, checks), "revenue", 2025).status == "mismatch"


def test_a_filing_without_calculation_data_is_not_checked_and_does_not_crash(mini_values, mini_annual, mini_filed_without_calculation):
    checks = run_checks(values=mini_values, annual=mini_annual, filed=mini_filed_without_calculation)
    assert check(checks, "balance_sheet_coverage", 2025).status == "not_checked"


def test_an_unclassified_statement_is_not_checked(mini_values, mini_annual):
    checks = run_checks(values=mini_values, annual=mini_annual, filed={2025: FiledStatements({}, {}, False)})
    assert check(checks, "balance_sheet_coverage", 2025).status == "not_checked"


def test_unassigned_detail_lists_the_uncovered_leaf(mini_values, mini_annual, mini_filed):
    coverage = check(run_checks(values=mini_values, annual=mini_annual, filed=mini_filed),
                     "balance_sheet_coverage", 2025)
    assert coverage.detail == "unassigned: mini:TreasuryBillsCurrent"


def test_coverage_is_not_checked_for_a_year_without_a_filing(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual=mini_annual, filed=mini_filed),
                 "balance_sheet_coverage", 2024).status == "not_checked"


def test_a_leaf_covered_through_its_subtotal_counts_as_assigned(mini_annual):
    checks = run_checks(values=[claim("book_equity", "us-gaap:StockholdersEquity")],
                        annual=mini_annual, filed=equity_subtotal_filing())
    coverage = check(checks, "balance_sheet_coverage", 2025)
    assert (coverage.status, coverage.detail) == ("pass", "")


def test_a_leaf_claimed_directly_and_through_its_subtotal_is_assigned_twice(mini_annual):
    values = [claim("book_equity", "us-gaap:StockholdersEquity"),
              claim("other_equity", "us-gaap:RetainedEarningsAccumulatedDeficit")]
    coverage = check(run_checks(values=values, annual=mini_annual, filed=equity_subtotal_filing()),
                     "balance_sheet_coverage", 2025)
    assert coverage.status == "fail"
    assert coverage.detail == "assigned twice: us-gaap:RetainedEarningsAccumulatedDeficit (book_equity, other_equity)"


def test_a_total_line_item_never_claims_a_leaf(mini_annual):
    values = [claim("book_equity", "us-gaap:StockholdersEquity"),
              claim("total_liabilities_and_equity", "us-gaap:LiabilitiesAndStockholdersEquity")]
    coverage = check(run_checks(values=values, annual=mini_annual, filed=equity_subtotal_filing()),
                     "balance_sheet_coverage", 2025)
    assert coverage.status == "pass"


def test_only_a_found_value_claims_a_leaf(mini_annual):
    values = [claim("book_equity", "us-gaap:StockholdersEquity", status="mismatch")]
    coverage = check(run_checks(values=values, annual=mini_annual, filed=equity_subtotal_filing()),
                     "balance_sheet_coverage", 2025)
    assert coverage.detail == ("unassigned: us-gaap:AdditionalPaidInCapital, "
                               "us-gaap:RetainedEarningsAccumulatedDeficit")


def test_income_bridge_passes_with_the_correct_operating_income(mini_values_with_operating_income, mini_annual, mini_filed):
    checks = run_checks(values=mini_values_with_operating_income, annual=mini_annual, filed=mini_filed)
    assert check(checks, "income_bridge", 2025).status == "pass"


def test_income_bridge_failure_names_both_figures(mini_values_with_operating_income, mini_annual, mini_filed):
    wrong = replace_value(mini_values_with_operating_income, "operating_income", 2025, 400.0)
    bridge = check(run_checks(values=wrong, annual=mini_annual, filed=mini_filed), "income_bridge", 2025)
    assert bridge.detail == "pretax_income 160.0 vs 410.0"


def test_gross_profit_bridge_passes_and_fails(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual=mini_annual, filed=mini_filed),
                 "gross_profit_bridge", 2025).status == "pass"
    wrong = replace_value(mini_values, "cost_of_revenue", 2025, 500.0)
    assert check(run_checks(values=wrong, annual=mini_annual, filed=mini_filed),
                 "gross_profit_bridge", 2025).status == "fail"


def test_balance_sheet_foots_passes_and_fails(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual=mini_annual, filed=mini_filed),
                 "balance_sheet_foots", 2025).status == "pass"
    wrong = replace_value(mini_values, "total_assets", 2025, 1100.0)
    assert check(run_checks(values=wrong, annual=mini_annual, filed=mini_filed),
                 "balance_sheet_foots", 2025).status == "fail"


def test_an_identity_holds_within_a_tenth_of_a_percent_of_the_total(mini_values, mini_annual, mini_filed):
    def bridge(revenue: float) -> str:
        values = replace_value(replace_value(mini_values, "gross_profit", 2025, 1000.0), "revenue", 2025, revenue)
        values = replace_value(values, "cost_of_revenue", 2025, 1000.0)
        return check(run_checks(values=values, annual=mini_annual, filed=mini_filed),
                     "gross_profit_bridge", 2025).status

    assert bridge(2001.0) == "pass"
    assert bridge(2001.5) == "fail"


def test_a_zero_total_needs_an_exact_match(mini_values, mini_annual, mini_filed):
    def foots(total_liabilities_and_equity: float) -> str:
        values = replace_value(mini_values, "total_assets", 2025, 0.0)
        values = replace_value(values, "total_liabilities_and_equity", 2025, total_liabilities_and_equity)
        return check(run_checks(values=values, annual=mini_annual, filed=mini_filed),
                     "balance_sheet_foots", 2025).status

    assert foots(0.0) == "pass"
    assert foots(0.01) == "fail"


def test_value_agreement_passes_per_year_without_per_item_rows(mini_values, mini_annual, mini_filed):
    checks = run_checks(values=mini_values, annual=mini_annual, filed=mini_filed)
    assert check(checks, "value_agreement", 2025).status == "pass"
    assert not [c for c in checks if c.name.startswith("value_agreement:")]


def test_value_agreement_failure_names_the_item_and_both_figures(mini_values, mini_annual, mini_filed):
    drifted = with_fact(mini_annual, "us-gaap:Revenues", 2025, 999.0)
    checks = run_checks(values=mini_values, annual=drifted, filed=mini_filed)
    assert check(checks, "value_agreement", 2025) == CheckResult("value_agreement", 2025, "fail", "revenue")
    assert check(checks, "value_agreement:revenue", 2025).detail == "us-gaap:Revenues: stored 999.0, filed 1000.0"


def test_a_comparative_year_is_checked_against_a_later_report(mini_values, mini_annual, mini_filed):
    assert check(run_checks(values=mini_values, annual=mini_annual, filed=mini_filed),
                 "value_agreement", 2024).status == "pass"
    drifted = with_fact(mini_annual, "us-gaap:Revenues", 2024, 499.0)
    checks = run_checks(values=mini_values, annual=drifted, filed=mini_filed)
    assert check(checks, "value_agreement:revenue", 2024).detail == "us-gaap:Revenues: stored 499.0, filed 500.0"


def test_value_agreement_is_not_checked_when_no_report_shows_the_period(mini_values, mini_annual):
    checks = run_checks(values=mini_values, annual=mini_annual, filed={})
    assert check(checks, "value_agreement", 2025).status == "not_checked"


def test_checks_cover_every_year_in_year_then_name_order(mini_values, mini_annual, mini_filed):
    checks = run_checks(values=mini_values, annual=mini_annual, filed=mini_filed)
    assert [(c.fiscal_year, c.name) for c in checks] == [
        (year, name) for year in (2024, 2025) for name in (
            "balance_sheet_coverage", "balance_sheet_foots", "gross_profit_bridge",
            "income_bridge", "value_agreement")]


def test_a_failure_turns_only_that_item_and_year_into_a_mismatch(mini_values, mini_annual, mini_filed):
    drifted = with_fact(mini_annual, "us-gaap:Revenues", 2025, 999.0)
    checks = run_checks(values=mini_values, annual=drifted, filed=mini_filed)
    applied = apply_check_failures(mini_values, checks)
    revenue = one(applied, "revenue", 2025)
    assert (revenue.status, revenue.value, revenue.detail) == (
        "mismatch", None, "us-gaap:Revenues: stored 999.0, filed 1000.0")
    untouched = [v for v in applied if (v.line_item, v.fiscal_year) != ("revenue", 2025)]
    assert untouched == [v for v in mini_values if (v.line_item, v.fiscal_year) != ("revenue", 2025)]

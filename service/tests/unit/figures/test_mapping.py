from dataclasses import replace
from datetime import date

import pytest

from solidus.figures.annual import AnnualFacts
from solidus.figures.annual_values import AnnualValues
from solidus.figures.filed_statements import build_filed_statements, FiledStatements
from solidus.figures.mapping import resolve, resolve_sources
from solidus.figures.not_reported import apply_declarations
from solidus.figures.shared_mappings import apply_examples
from solidus.figures.statement_totals import supplement_statements
from solidus.kernel.records import CalculationArc, Fact, FiledRow, LineItemMapping, LineItemValue, MappingExample, NotReportedDeclaration, Period


def one(result: list[LineItemValue], line_item: str, fiscal_year: int) -> LineItemValue:
    [item] = [v for v in result if v.line_item == line_item and v.fiscal_year == fiscal_year]
    return item


def value(result: list[LineItemValue], line_item: str, fiscal_year: int) -> tuple[float | None, str]:
    item = one(result, line_item, fiscal_year)
    return item.value, item.status


def annual_fact(concept: str, fiscal_year: int, amount: float) -> Fact:
    period = Period(date(fiscal_year, 1, 1), date(fiscal_year, 12, 31))
    return Fact(concept, "USD", period, amount, f"A-{fiscal_year}", "10-K", date(fiscal_year + 1, 2, 15))


def test_standard_tag_on_the_statement_resolves(mini_resolved):
    assert value(mini_resolved, "revenue", 2025) == (1000.0, "resolved")


def test_a_line_the_company_does_not_present_is_unmapped_not_guessed(mini_resolved):
    assert value(mini_resolved, "operating_income", 2025) == (None, "unmapped")


def test_total_liabilities_without_its_tag_is_unmapped_not_derived_from_equity(mini_resolved):
    assert value(mini_resolved, "total_liabilities", 2025) == (None, "unmapped")


def test_a_tag_that_only_appears_in_a_note_is_a_mismatch(annual_with_note_only_debt, mini_filed):
    result = resolve(annual_values=AnnualValues(annual_with_note_only_debt, mini_filed), stored=[])
    item = one(result, "long_term_debt", 2025)
    assert item.status == "mismatch" and "outside the balance statement" in item.detail and item.value is None


def test_a_stored_mapping_takes_precedence_and_respects_its_years(mini_annual, mini_filed):
    stored = [LineItemMapping("operating_income",
                      "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense", 2025, None, "agent")]
    result = resolve(annual_values=AnnualValues(mini_annual, mini_filed), stored=stored)
    assert value(result, "operating_income", 2025) == (150.0, "computed")
    assert value(result, "operating_income", 2024) == (None, "unmapped")


def test_a_unique_label_match_maps_a_company_tag(mini_annual_with_custom_operating_income, filed_with_label):
    result = resolve(annual_values=AnnualValues(mini_annual_with_custom_operating_income, filed_with_label), stored=[])
    item = one(result, "operating_income", 2025)
    assert item.status == "resolved" and item.expression == "mini:IncomeFromOperations"


def test_every_value_is_an_annual_figure_in_registry_then_year_order(mini_resolved):
    assert all(v.period_type == "FY" and v.fiscal_quarter is None for v in mini_resolved)
    assert [(v.line_item, v.fiscal_year) for v in mini_resolved[:4]] == [
        ("revenue", 2024), ("revenue", 2025), ("net_income", 2024), ("net_income", 2025)]
    assert one(mini_resolved, "revenue", 2025).period_end == date(2025, 12, 31)


def test_details_name_the_source(mini_resolved, mini_annual_with_custom_operating_income, filed_with_label):
    assert one(mini_resolved, "revenue", 2025).detail == ""
    assert one(mini_resolved, "operating_income", 2025).detail == "no source found"
    labelled = resolve(annual_values=AnnualValues(mini_annual_with_custom_operating_income, filed_with_label),
                       stored=[])
    assert one(labelled, "operating_income", 2025).detail == 'matched the filed row "Income from operations"'


def test_a_stored_mapping_off_the_statement_is_a_mismatch(mini_annual_with_custom_operating_income, mini_filed):
    stored = [LineItemMapping("operating_income", "mini:IncomeFromOperations", None, None, "agent")]
    result = resolve(annual_values=AnnualValues(mini_annual_with_custom_operating_income, mini_filed), stored=stored)
    item = one(result, "operating_income", 2025)
    assert (item.value, item.status) == (None, "mismatch")
    assert item.detail == "mini:IncomeFromOperations is tagged outside the income statement"


def test_a_stored_mapping_without_a_value_is_unmapped(mini_annual_with_custom_operating_income, filed_with_label):
    stored = [LineItemMapping("operating_income", "mini:IncomeFromOperations", None, None, "agent")]
    result = resolve(annual_values=AnnualValues(mini_annual_with_custom_operating_income, filed_with_label),
                     stored=stored)
    assert value(result, "operating_income", 2025) == (150.0, "resolved")
    assert one(result, "operating_income", 2025).detail == "stored mapping"
    item = one(result, "operating_income", 2024)
    assert (item.value, item.status) == (None, "unmapped")
    assert item.detail == "stored mapping has no value for mini:IncomeFromOperations"


def test_the_last_stored_mapping_covering_a_year_wins(mini_annual, mini_filed):
    stored = [LineItemMapping("cash", "us-gaap:CashAndCashEquivalentsAtCarryingValue", None, None, "agent"),
              LineItemMapping("cash", "us-gaap:CashAndCashEquivalentsAtCarryingValue + mini:TreasuryBillsCurrent",
                              2025, 2025, "agent")]
    result = resolve(annual_values=AnnualValues(mini_annual, mini_filed), stored=stored)
    assert value(result, "cash", 2024) == (150.0, "resolved")
    assert value(result, "cash", 2025) == (500.0, "computed")


def test_two_rows_matching_a_label_with_different_concepts_give_no_match(mini_annual_with_custom_operating_income, mini):
    rows = [FiledRow("income", 98 + i, 1, concept, "Operating income", False,
                     Period(date(2025, 1, 1), date(2025, 12, 31)), 150.0)
            for i, concept in enumerate(("mini:IncomeFromOperations", "mini:OtherOperatingIncome"))]
    filed = {2025: replace(mini, rows={**mini.rows, "income": [*mini.rows["income"], *rows]})}
    result = resolve(annual_values=AnnualValues(mini_annual_with_custom_operating_income, filed), stored=[])
    assert value(result, "operating_income", 2025) == (None, "unmapped")


def test_a_company_that_switches_tags_resolves_each_year_from_its_own_default():
    facts = [annual_fact("us-gaap:SalesRevenueNet", 2023, 80.0),
             annual_fact("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", 2024, 90.0),
             annual_fact("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", 2025, 100.0)]
    result = resolve(annual_values=AnnualValues(AnnualFacts(facts, years=10), {}), stored=[])
    revenue = [(v.fiscal_year, v.value, v.expression) for v in result if v.line_item == "revenue"]
    assert revenue == [
        (2023, 80.0, "us-gaap:SalesRevenueNet"),
        (2024, 90.0, "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"),
        (2025, 100.0, "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"),
    ]


def test_an_other_bucket_needs_a_stored_mapping(mini_annual, mini_filed, mini_resolved):
    assert not [v for v in mini_resolved if v.line_item == "other_assets"]
    stored = [LineItemMapping("other_assets", "mini:TreasuryBillsCurrent", None, None, "agent")]
    result = resolve(annual_values=AnnualValues(mini_annual, mini_filed), stored=stored)
    assert value(result, "other_assets", 2024) == (100.0, "resolved")
    assert value(result, "other_assets", 2025) == (200.0, "resolved")


def test_a_cover_item_is_not_checked_against_the_statements(mini_annual_facts, mini_filed):
    shares = Fact("dei:EntityCommonStockSharesOutstanding", "shares", Period(None, date(2025, 12, 31)), 42.0,
                  "0000000000-26-000001", "10-K", date(2026, 2, 15))
    annual = AnnualFacts([*mini_annual_facts, shares], years=10)
    result = resolve(annual_values=AnnualValues(annual, mini_filed), stored=[])
    assert value(result, "shares_outstanding", 2025) == (42.0, "resolved")


def test_an_unclassified_statement_is_resolved_without_the_check(annual_with_note_only_debt, mini):
    filed = {2025: replace(mini, rows={"balance": mini.rows["balance"]})}
    result = resolve(annual_values=AnnualValues(annual_with_note_only_debt, filed), stored=[])
    assert value(result, "revenue", 2025) == (1000.0, "resolved")
    assert one(result, "long_term_debt", 2025).status == "mismatch"


def test_a_later_default_on_the_statement_beats_an_earlier_one_off_it(mini_annual_facts, mini):
    convertible = Fact("us-gaap:ConvertibleDebtNoncurrent", "USD", Period(None, date(2025, 12, 31)), 280.0,
                       "0000000000-26-000001", "10-K", date(2026, 2, 15))
    balance = [replace(row, concept=convertible.concept, value=280.0)
               if row.concept == "us-gaap:LongTermDebtNoncurrent" else row
               for row in mini.rows["balance"]]
    filed = {2025: replace(mini, rows={**mini.rows, "balance": balance})}
    annual = AnnualFacts([*mini_annual_facts, convertible], years=10)
    result = resolve(annual_values=AnnualValues(annual, filed), stored=[])
    item = one(result, "long_term_debt", 2025)
    assert (item.value, item.status, item.expression) == (280.0, "resolved", "us-gaap:ConvertibleDebtNoncurrent")


def test_a_label_match_rescues_a_default_off_the_statement(mini_annual_facts, filed_with_label):
    fiscal_2025 = Period(date(2025, 1, 1), date(2025, 12, 31))
    facts = [*mini_annual_facts,
             Fact("us-gaap:OperatingIncomeLoss", "USD", fiscal_2025, 999.0, "0000000000-26-000001", "10-K",
                  date(2026, 2, 15)),
             Fact("mini:IncomeFromOperations", "USD", fiscal_2025, 150.0, "0000000000-26-000001", "10-K",
                  date(2026, 2, 15))]
    result = resolve(annual_values=AnnualValues(AnnualFacts(facts, years=10), filed_with_label), stored=[])
    item = one(result, "operating_income", 2025)
    assert (item.value, item.status, item.expression) == (150.0, "resolved", "mini:IncomeFromOperations")


FISCAL_2025 = Period(date(2025, 1, 1), date(2025, 12, 31))
NOTES_DETAIL = "from the notes, not shown on the income statement"


def _with_annual_facts(mini_annual_facts, *concept_values: tuple[str, float]) -> AnnualFacts:
    extra = [Fact(concept, "USD", FISCAL_2025, amount, "0000000000-26-000001", "10-K", date(2026, 2, 15))
             for concept, amount in concept_values]
    return AnnualFacts([*mini_annual_facts, *extra], years=10)


def test_a_notes_allowed_item_valued_only_off_the_statement_resolves_from_the_notes(mini_annual_facts, mini_filed):
    annual = _with_annual_facts(mini_annual_facts, ("us-gaap:InterestExpense", 12.0))
    item = one(resolve(annual_values=AnnualValues(annual, mini_filed), stored=[]), "interest_expense", 2025)
    assert (item.value, item.status, item.expression, item.detail) == (
        12.0, "resolved", "us-gaap:InterestExpense", NOTES_DETAIL)


def test_an_item_not_allowed_from_the_notes_is_still_a_mismatch_off_the_statement(annual_with_note_only_debt, mini_filed):
    result = resolve(annual_values=AnnualValues(annual_with_note_only_debt, mini_filed), stored=[])
    item = one(result, "long_term_debt", 2025)
    assert (item.value, item.status, item.detail) == (
        None, "mismatch", "us-gaap:LongTermDebt is tagged outside the balance statement")


def test_a_notes_allowed_item_still_prefers_a_default_on_the_statement(mini_annual_facts, mini):
    annual = _with_annual_facts(mini_annual_facts, ("us-gaap:InterestExpense", 12.0),
                                ("us-gaap:InterestExpenseNonoperating", 11.0))
    row = FiledRow("income", 98, 1, "us-gaap:InterestExpenseNonoperating", "Interest expense", False,
                   FISCAL_2025, 11.0)
    filed = {2025: replace(mini, rows={**mini.rows, "income": [*mini.rows["income"], row]})}
    item = one(resolve(annual_values=AnnualValues(annual, filed), stored=[]), "interest_expense", 2025)
    assert (item.value, item.status, item.expression, item.detail) == (
        11.0, "resolved", "us-gaap:InterestExpenseNonoperating", "")


def test_a_stored_mapping_for_a_notes_allowed_item_is_accepted_off_the_statement(mini_annual_facts, mini_filed):
    annual = _with_annual_facts(mini_annual_facts, ("mini:InterestOnNotes", 7.0))
    stored = [LineItemMapping("interest_expense", "mini:InterestOnNotes", None, None, "agent")]
    item = one(resolve(annual_values=AnnualValues(annual, mini_filed), stored=stored), "interest_expense", 2025)
    assert (item.value, item.status, item.detail) == (7.0, "resolved", NOTES_DETAIL)


def test_a_lease_adoption_balance_dated_after_the_year_end_is_not_that_years_value(mini_annual_facts, mini_filed):
    adoption = Fact("us-gaap:OperatingLeaseRightOfUseAsset", "USD", Period(None, date(2026, 1, 1)), 75.0,
                    "0000000000-26-000001", "10-K", date(2026, 2, 15))
    annual = AnnualFacts([*mini_annual_facts, adoption], years=10)
    values = resolve(annual_values=AnnualValues(annual, mini_filed), stored=[])
    [lease] = [v for v in values if v.line_item == "operating_lease_assets" and v.fiscal_year == 2025]
    assert (lease.value, lease.status) == (None, "unmapped")


def test_a_year_without_that_filed_statement_says_the_check_did_not_run(mini_annual, mini_filed, mini_resolved):
    assert one(mini_resolved, "revenue", 2025).detail == ""
    revenue = one(mini_resolved, "revenue", 2024)
    assert (revenue.status, revenue.detail) == ("resolved", "not checked: no filed income statement for this year")
    stored = [LineItemMapping("short_term_investments", "mini:TreasuryBillsCurrent", None, None, "agent")]
    result = resolve(annual_values=AnnualValues(mini_annual, mini_filed), stored=stored)
    bills = one(result, "short_term_investments", 2024)
    assert (bills.status, bills.detail) == (
        "resolved", "stored mapping; not checked: no filed balance statement for this year")


def test_an_unclassified_statement_marks_its_items_not_checked(annual_with_note_only_debt, mini):
    filed = {2025: replace(mini, rows={"balance": mini.rows["balance"]})}
    revenue = one(resolve(annual_values=AnnualValues(annual_with_note_only_debt, filed), stored=[]), "revenue", 2025)
    assert revenue.detail == "not checked: no filed income statement for this year"


def test_a_cover_item_never_carries_the_not_checked_note(mini_annual_facts):
    shares = Fact("dei:EntityCommonStockSharesOutstanding", "shares", Period(None, date(2025, 12, 31)), 42.0,
                  "0000000000-26-000001", "10-K", date(2026, 2, 15))
    result = resolve(annual_values=AnnualValues(AnnualFacts([*mini_annual_facts, shares], years=10), {}), stored=[])
    assert one(result, "shares_outstanding", 2025).detail == ""


def test_a_stored_mapping_over_a_companys_own_tag_resolves_and_says_where_the_amount_comes_from(
        annual_without_treasury_bills, mini_filed):
    stored = [LineItemMapping("short_term_investments", "mini:TreasuryBillsCurrent", None, None, "agent")]
    result = resolve(annual_values=AnnualValues(annual_without_treasury_bills, mini_filed), stored=stored)
    bills = one(result, "short_term_investments", 2025)
    assert (bills.value, bills.status, bills.detail) == (200.0, "resolved", (
        "stored mapping; mini:TreasuryBillsCurrent is not in the SEC's company facts; its amount comes from the "
        "filed statement"))
    assert value(result, "short_term_investments", 2024) == (100.0, "resolved")


def test_a_tag_outside_company_facts_found_by_its_label_says_where_the_amount_comes_from(
        mini_annual, filed_with_label):
    result = resolve(annual_values=AnnualValues(mini_annual, filed_with_label), stored=[])
    operating_income = one(result, "operating_income", 2025)
    assert (operating_income.value, operating_income.status, operating_income.expression) == (
        150.0, "resolved", "mini:IncomeFromOperations")
    assert operating_income.detail == (
        'matched the filed row "Income from operations"; mini:IncomeFromOperations is not in the SEC\'s company '
        "facts; its amount comes from the filed statement")


def test_a_formula_with_a_tag_outside_company_facts_is_computed_and_names_that_tag(
        annual_without_treasury_bills, mini_filed):
    formula = "mini:TreasuryBillsCurrent + us-gaap:PropertyPlantAndEquipmentNet"
    stored = [LineItemMapping("other_assets", formula, None, None, "agent")]
    result = resolve(annual_values=AnnualValues(annual_without_treasury_bills, mini_filed), stored=stored)
    other_assets = one(result, "other_assets", 2025)
    assert (other_assets.value, other_assets.status, other_assets.expression) == (600.0, "computed", formula)
    assert other_assets.detail == (
        "stored mapping; mini:TreasuryBillsCurrent is not in the SEC's company facts; its amount comes from the "
        "filed statement")


def test_a_revenue_row_under_an_older_tag_is_found_by_its_label_when_the_standard_total_is_only_in_a_note(
        mini_annual_facts, mini):
    income = [replace(row, concept="us-gaap:SalesRevenueGoodsNet", label="Net revenues")
              if row.concept == "us-gaap:Revenues" else row for row in mini.rows["income"]]
    filed = {2025: replace(mini, rows={**mini.rows, "income": income})}
    in_a_note = [replace(each, value=1010.0) if each.concept == "us-gaap:Revenues" else each
                 for each in mini_annual_facts]

    result = resolve(annual_values=AnnualValues(AnnualFacts(in_a_note, years=10), filed), stored=[])

    item = one(result, "revenue", 2025)
    assert (item.value, item.status, item.expression) == (1000.0, "resolved", "us-gaap:SalesRevenueGoodsNet")


def test_the_total_that_shows_the_rows_amount_is_taken_when_the_rows_own_tag_has_another_in_company_facts(
        mini_annual_facts, mini):
    income = [replace(row, concept="us-gaap:SalesRevenueGoodsNet", label="NET OPERATING REVENUES")
              if row.concept == "us-gaap:Revenues" else row for row in mini.rows["income"]]
    filed = {2025: replace(mini, rows={**mini.rows, "income": income})}
    facts = [each for each in mini_annual_facts if each.concept != "us-gaap:Revenues"]
    extra = [Fact(concept, "USD", FISCAL_2025, amount, "0000000000-26-000001", "10-K", date(2026, 2, 15))
             for concept, amount in (("us-gaap:Revenues", 1010.0), ("us-gaap:SalesRevenueNet", 1000.0),
                                     ("us-gaap:SalesRevenueGoodsNet", 900.0))]

    result = resolve(annual_values=AnnualValues(AnnualFacts([*facts, *extra], years=10), filed), stored=[])

    item = one(result, "revenue", 2025)
    assert (item.value, item.status, item.expression) == (1000.0, "resolved", "us-gaap:SalesRevenueNet")
    assert item.detail == 'the filed row "NET OPERATING REVENUES" shows this amount'


def income_row(concept: str, label: str, fiscal_year: int, amount: float, position: int = 1) -> FiledRow:
    period = Period(date(fiscal_year, 1, 1), date(fiscal_year, 12, 31))
    return FiledRow("income", position, 1, concept, label, False, period, amount)


def report_of(mini, *rows: FiledRow):
    return replace(mini, rows={**mini.rows, "income": list(rows)})


def revenue_of_2024(mini, earlier_rows, later_rows, extra_facts: dict[str, float], facts) -> LineItemValue:
    period = Period(date(2024, 1, 1), date(2024, 12, 31))
    added = [Fact(concept, "USD", period, amount, "0000000000-25-000001", "10-K", date(2025, 2, 15))
             for concept, amount in extra_facts.items()]
    filed = {2024: report_of(mini, *earlier_rows), 2025: report_of(mini, *later_rows)}
    result = resolve(annual_values=AnnualValues(AnnualFacts([*facts, *added], years=10), filed), stored=[])
    return one(result, "revenue", 2024)


def without_revenue_of_2024(facts):
    return [each for each in facts if not (each.concept == "us-gaap:Revenues" and each.period.end.year == 2024)]


def test_the_figure_a_later_report_restates_is_taken_over_the_one_the_years_own_report_showed(mini_annual_facts, mini):
    item = revenue_of_2024(
        mini,
        [income_row("us-gaap:SalesRevenueGoodsNet", "Net revenues", 2024, 900.0)],
        [income_row("us-gaap:Revenues", "Net revenues", 2024, 908.0)],
        {"us-gaap:Revenues": 908.0, "us-gaap:SalesRevenueGoodsNet": 900.0},
        without_revenue_of_2024(mini_annual_facts))

    assert (item.value, item.status, item.expression) == (908.0, "resolved", "us-gaap:Revenues")
    assert item.detail == "shown under this tag by a later annual report"


def test_no_label_is_read_in_the_years_own_report_when_a_later_report_shows_the_year_under_another_tag(
        mini_annual_facts, mini):
    item = revenue_of_2024(
        mini,
        [income_row("us-gaap:SalesRevenueGoodsNet", "Net revenues", 2024, 900.0)],
        [income_row("mini:RevenueRecast", "Net revenues", 2024, 908.0)],
        {"us-gaap:SalesRevenueGoodsNet": 900.0, "us-gaap:Revenues": 1010.0},
        without_revenue_of_2024(mini_annual_facts))

    assert (item.value, item.status) == (None, "mismatch")


def test_a_label_is_still_read_when_a_later_report_shows_the_year_under_the_same_tag(mini_annual_facts, mini):
    item = revenue_of_2024(
        mini,
        [income_row("us-gaap:SalesRevenueGoodsNet", "Net revenues", 2024, 900.0)],
        [income_row("us-gaap:SalesRevenueGoodsNet", "Net revenues", 2024, 908.0)],
        {"us-gaap:SalesRevenueGoodsNet": 908.0, "us-gaap:Revenues": 1010.0},
        without_revenue_of_2024(mini_annual_facts))

    assert (item.value, item.status, item.expression) == (908.0, "resolved", "us-gaap:SalesRevenueGoodsNet")


def test_a_revenue_label_is_refused_when_another_sales_row_is_larger(mini_annual_facts, mini):
    item = revenue_of_2024(
        mini,
        [income_row("us-gaap:SalesRevenueGoodsNet", "Net sales", 2024, 800.0),
         income_row("mini:SalesAndFinanceRevenue", "Total sales and finance revenue", 2024, 1000.0, position=2),
         income_row("us-gaap:CostOfRevenue", "Cost of sales", 2024, 1200.0, position=3)],
        [],
        {"us-gaap:SalesRevenueGoodsNet": 800.0, "us-gaap:Revenues": 1010.0},
        without_revenue_of_2024(mini_annual_facts))

    assert (item.value, item.status) == (None, "mismatch")


def test_a_larger_cost_or_expense_row_does_not_make_a_revenue_row_a_sub_total(mini_annual_facts, mini):
    item = revenue_of_2024(
        mini,
        [income_row("us-gaap:SalesRevenueGoodsNet", "Net sales", 2024, 800.0),
         income_row("us-gaap:CostOfRevenue", "Cost of sales", 2024, 900.0, position=2),
         income_row("us-gaap:SellingAndMarketingExpense", "Sales and marketing", 2024, 950.0, position=3)],
        [],
        {"us-gaap:SalesRevenueGoodsNet": 800.0, "us-gaap:Revenues": 1010.0},
        without_revenue_of_2024(mini_annual_facts))

    assert (item.value, item.status) == (800.0, "resolved")


@pytest.mark.parametrize("label,parent,extra,expected", [
    ("Acquisitions, net of cash acquired", "Investing", False, 120),
    ("Acquisitions, net of cash acquired, all others", "Investing", False, None),
    ("Acquisitions, net of cash acquired", "Financing", False, None),
    ("Acquisitions, net of cash acquired", "Investing", True, None),
])
def test_acquisition_rules_require_a_complete_line_in_investing_cash_flow(label, parent, extra, expected):
    fact = annual_fact("ex:Acquisitions", 2025, 120)
    row = FiledRow("cash_flow", 1, 1, fact.concept, label, False, fact.period, fact.value, unit="USD")
    rows = [row, replace(row, concept="ex:Purchase", label="Purchase of a business")] if extra else [row]
    parents = {fact.concept: f"us-gaap:NetCashProvidedByUsedIn{parent}Activities"}
    report = FiledStatements({"cash_flow": rows}, {}, True, {"cash_flow": parents})
    annual = AnnualValues(AnnualFacts([fact], years=1), {2025: report})

    result = resolve_sources(annual_values=annual, stored=[])

    assert one(result.values, "acquisitions", 2025).value == expected
    assert "acquisitions" not in result.quarterly


@pytest.mark.parametrize("problem", ["none", "conflict", "sign", "total", "taxonomy", "override", "duplicate"])
def test_mapping_examples_are_suggestions_and_never_override_ambiguous_or_explicit_sources(problem):
    fact = annual_fact("ex:Overhead", 2025, 92)
    label = "General and administrative"
    row = FiledRow("income", 1, 1, fact.concept, label, False, fact.period, fact.value, unit="USD")
    rows = [row, replace(row, concept="ex:Another")] if problem == "duplicate" else [row]
    report = FiledStatements({"income": rows}, {}, False)
    annual = AnnualValues(AnnualFacts([fact], years=1), {2025: report})
    tag = "us-gaap:Overhead" if problem == "taxonomy" else "other:Overhead"
    example = MappingExample("general_admin", tag, label, "USD", problem == "sign", problem == "total")
    examples = [example, replace(example, line_item="other_assets")] if problem == "conflict" else [example]
    mapping = LineItemMapping("general_admin", "ex:Missing", 2025, 2025, "agent")
    direct = resolve(annual_values=annual, stored=[mapping] if problem == "override" else [])

    result = apply_examples(direct, annual, examples)

    assert one(result, "general_admin", 2025).value == (92 if problem == "none" else None)


def test_a_marketing_line_cannot_replace_the_full_selling_and_marketing_amount_from_the_notes():
    part = annual_fact("us-gaap:MarketingExpense", 2025, 12)
    full = annual_fact("us-gaap:SellingAndMarketingExpense", 2025, 32)
    row = FiledRow("income", 1, 1, part.concept, "Marketing", False, part.period, part.value, unit="USD")
    report = FiledStatements({"income": [row]}, {}, False)
    annual = AnnualValues(AnnualFacts([part, full], years=1), {2025: report})

    result = resolve(annual_values=annual, stored=[])

    assert one(result, "sales_marketing", 2025).value == 32


@pytest.mark.parametrize("reverse", [True, False])
def test_conflicting_duplicates_cannot_supply_a_reusable_amount(mini_inputs, annual_without_treasury_bills, reverse):
    original = mini_inputs["facts"]
    bill = next(f for f in original if f.concept == "mini:TreasuryBillsCurrent" and f.value == 200)
    facts = [*original, replace(bill, value=201)]
    report = build_filed_statements(**{**mini_inputs, "facts": facts[::-1] if reverse else facts})
    annual = AnnualValues(annual_without_treasury_bills, {2025: report})
    example = MappingExample("short_term_investments", "ex:TreasuryBillsCurrent", "Treasury bills", "USD", False, False)

    result = apply_examples(resolve(annual_values=annual, stored=[]), annual, [example])

    assert report.value("balance", bill.concept, bill.period.end) is None
    assert one(result, "short_term_investments", 2025).value is None


def test_a_rejected_filed_total_cannot_be_hidden_by_the_formula():
    facts = [annual_fact("us-gaap:Revenues", 2025, 90), annual_fact("us-gaap:CostOfRevenue", 2025, 40),
             annual_fact("ex:Margin", 2025, 45)]
    rows = [FiledRow("income", pos, 1, fact.concept, label, False, fact.period, fact.value, unit="USD")
            for pos, (fact, label) in enumerate(zip(facts, ["Revenue", "Cost of revenue", "Gross profit"]))]
    annual = AnnualValues(AnnualFacts(facts, years=1), {2025: FiledStatements({"income": rows}, {}, False)})
    example = MappingExample("gross_profit", "other:Margin", "Gross profit", "USD", False, False)

    checked = apply_examples(resolve(annual_values=annual, stored=[]), annual, [example])
    result = one(supplement_statements(checked, annual), "gross_profit", 2025)

    assert result.value is None and result.status == "unmapped"
    assert "needs review" in result.detail

    declaration = NotReportedDeclaration("gross_profit", None, None)
    [declared] = apply_declarations([result], [declaration], annual.filed, annual.annual, [])
    assert declared.status == "unmapped" and "needs review" in declared.detail


@pytest.mark.parametrize("caption,amount,expected", [
    ("Acquisitions, net of cash acquired", 40, 40),
    ("Acquisitions, net of cash acquired", 41, None),
    ("Acquisitions, net of cash acquired, all others", 40, None),
])
def test_a_qualified_line_needs_the_inline_caption_even_for_a_direct_proposal(caption, amount, expected):
    fact = annual_fact("ex:Purchases", 2025, 40)
    label = "Acquisitions, net of cash acquired, all others"
    row = FiledRow("cash_flow", 1, 1, fact.concept, label, False, fact.period, fact.value, unit="USD")
    parents = {row.concept: "us-gaap:NetCashProvidedByUsedInInvestingActivities"}
    report = FiledStatements({"cash_flow": [row]}, {}, True, {"cash_flow": parents})
    confirmed = report.with_inline_labels({(row.concept, row.period, amount): caption})
    annual = AnnualValues(AnnualFacts([fact], years=1), {2025: confirmed})
    proposal = LineItemMapping("acquisitions", row.concept, 2025, 2025, "agent")

    for mappings in ([], [proposal]):
        result = resolve(annual_values=annual, stored=mappings)

        assert one(result, "acquisitions", 2025).value == expected


@pytest.mark.parametrize("issue", [None, "bad total", "unknown", "possible dividend", "missing"])
def test_dividends_are_absent_only_for_a_complete_classified_financing_total(issue):
    fact = annual_fact("us-gaap:NetCashProvidedByUsedInFinancingActivities", 2025, -12)
    total = FiledRow("cash_flow", 1, 1, fact.concept, "Financing", True, fact.period, fact.value, unit="USD")
    part = replace(total, concept="ex:Unknown" if issue == "unknown" else "us-gaap:RepaymentsOfDebt",
                   label="Cash dividends" if issue == "possible dividend" else "Debt repayment",
                   is_total=False, value=13 if issue == "bad total" else 12)
    rows = [total] if issue == "missing" else [total, part]
    arcs = [CalculationArc("financing", total.concept, part.concept, -1)]
    report = FiledStatements({"cash_flow": rows}, {}, True, calculations={"cash_flow": arcs})
    annual = AnnualValues(AnnualFacts([fact], years=1), {2025: report})

    result = supplement_statements(resolve(annual_values=annual, stored=[]), annual)

    assert value(result, "dividends_paid", 2025) == (None, "unmapped" if issue else "not_reported")


@pytest.mark.parametrize("issue", [None, "bad total", "another debt", "overlap"])
def test_current_debt_combines_only_distinct_qualified_siblings(mini_annual, issue):
    total = FiledRow("balance", 1, 1, "us-gaap:LiabilitiesCurrent", "Current liabilities", True,
                     Period(None, date(2025, 12, 31)), 101 if issue == "bad total" else 100, unit="USD")
    loan = replace(total, concept="us-gaap:NotesAndLoansPayable", label="Loans and notes payable", value=12)
    due = replace(total, concept="us-gaap:LongTermDebtAndCapitalLeaseObligationsCurrent",
                  label="Current maturities of long-term debt", value=34)
    other = replace(total, concept="ex:Remaining", label="Other debt" if issue == "another debt" else "Taxes", value=54)
    parts = [loan, due, other]
    parents = {r.concept: total.concept for r in parts}
    if issue == "overlap":
        parents[loan.concept] = due.concept
    arcs = [CalculationArc("liabilities", parent, tag, 1) for tag, parent in parents.items()]
    report = FiledStatements({"balance": [total, *parts]}, {}, True, {"balance": parents},
                             calculations={"balance": arcs})
    annual = AnnualValues(mini_annual, {2025: report})

    result = resolve_sources(annual_values=annual, stored=[])

    assert one(result.values, "current_debt", 2025).value == (None if issue else 46)
    assert "current_debt" not in result.quarterly

    if issue is None:
        for component in (loan, due):
            mapping = LineItemMapping("current_debt", component.concept, 2025, None, "agent")
            assert value(resolve(annual_values=annual, stored=[mapping]), "current_debt", 2025) == (None, "mismatch")


@pytest.mark.parametrize("prefix", [None, "", "  ", "+ ", "- "])
def test_a_standard_acquisition_subtotal_is_blocked_on_load_and_in_proposals(prefix):
    tag = "us-gaap:PaymentsToAcquireBusinessesNetOfCashAcquired"
    fact = annual_fact(tag, 2025, 40)
    row = FiledRow("cash_flow", 1, 1, tag, "Acquisitions, net of cash acquired, all others", False,
                   fact.period, fact.value, unit="USD")
    other = replace(row, concept="ex:Purchase", label="Acquisition of a business", value=60)
    parents = {r.concept: "us-gaap:NetCashProvidedByUsedInInvestingActivities" for r in (row, other)}
    report = FiledStatements({"cash_flow": [row, other]}, {}, True, {"cash_flow": parents})
    annual = AnnualValues(AnnualFacts([fact], years=1), {2025: report})
    stored = [] if prefix is None else [LineItemMapping("acquisitions", prefix + tag, 2025, None, "agent")]

    result = resolve(annual_values=annual, stored=stored)

    assert value(result, "acquisitions", 2025) == (None, "mismatch")


@pytest.mark.parametrize("later_total,later_caption,expected", [
    (-40, "Acquisitions", 40), (-39, "Acquisitions", None), (-40, "Other purchases", None),
])
def test_a_later_filing_can_confirm_the_same_row_with_a_complete_calculation(later_total, later_caption, expected):
    tag = "us-gaap:PaymentsToAcquireBusinessesNetOfCashAcquired"
    parent = "us-gaap:NetCashProvidedByUsedInInvestingActivities"
    fact = annual_fact(tag, 2024, 40)
    row = FiledRow("cash_flow", 1, 1, tag, "Acquisitions", False, fact.period, fact.value, unit="USD")
    total = replace(row, concept=parent, value=-50, label="Investing", is_total=True)
    arcs = [CalculationArc("investing", parent, row.concept, -1)]
    report = FiledStatements({"cash_flow": [row, total]}, {}, True, {"cash_flow": {tag: parent}},
                             calculations={"cash_flow": arcs})
    later = replace(report, rows={"cash_flow": [replace(row, label=later_caption), replace(total, value=later_total)]})
    annual = AnnualValues(AnnualFacts([fact, annual_fact(tag, 2025, 23)], years=2), {2024: report, 2025: later})

    result = resolve(annual_values=annual, stored=[])

    assert one(result, "acquisitions", 2024).value == expected


@pytest.mark.parametrize("original_tag", ["ex:PreviousTotal", "us-gaap:PaymentsToAcquireBusinessesNetOfCashAcquired"])
def test_a_later_filing_cannot_restate_a_total_using_an_acquisition_subtotal(original_tag):
    tag = "us-gaap:PaymentsToAcquireBusinessesNetOfCashAcquired"
    parent = "us-gaap:NetCashProvidedByUsedInInvestingActivities"
    fact = annual_fact(tag, 2024, 40)
    original = FiledRow("cash_flow", 1, 1, original_tag, "Acquisitions", False, fact.period, 100, unit="USD")
    subtotal = replace(original, concept=tag, label="Acquisitions, net of cash acquired, all others", value=40)
    separate = replace(original, concept="ex:Separate", label="Other acquisition", value=60)
    old = FiledStatements({"cash_flow": [original]}, {}, True, {"cash_flow": {original_tag: parent}})
    later = FiledStatements({"cash_flow": [subtotal, separate]}, {}, True,
                            {"cash_flow": {r.concept: parent for r in [subtotal, separate]}})
    annual = AnnualValues(AnnualFacts([fact, annual_fact(tag, 2025, 23)], years=2), {2024: old, 2025: later})

    result = resolve(annual_values=annual, stored=[])

    assert value(result, "acquisitions", 2024) == (None, "mismatch")

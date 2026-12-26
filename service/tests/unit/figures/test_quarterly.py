from datetime import date, timedelta

import pytest

from solidus.figures.fiscal_years import FiscalYearReference
from solidus.figures.quarterly import quarterly_values, trailing_twelve_months
from solidus.kernel.records import Fact, LineItemValue, Period

REFERENCE = FiscalYearReference(date(2025, 12, 31), 2025)
REVENUE = "us-gaap:Revenues"
COST = "us-gaap:CostOfRevenue"
CFO = "us-gaap:NetCashProvidedByUsedInOperatingActivities"
SHARES = "us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding"
CASH = "us-gaap:CashAndCashEquivalentsAtCarryingValue"

EXPRESSIONS = {
    "revenue": REVENUE,
    "cfo": CFO,
    "diluted_shares": SHARES,
    "cash": CASH,
    "long_term_debt": "us-gaap:LongTermDebtNoncurrent",
    "current_debt": "us-gaap:LongTermDebtCurrent",
}


def day(text: str) -> date:
    return date.fromisoformat(text)


def reference_at(end: str) -> FiscalYearReference:
    return FiscalYearReference(day(end), day(end).year)


def fact(concept: str, start: str | None, end: str, value: float, *, form: str = "10-Q",
         filed: str | None = None, accession: str = "A", unit: str = "USD") -> Fact:
    period = Period(day(start) if start else None, day(end))
    filed_on = day(filed) if filed else period.end + timedelta(days=40)
    return Fact(concept, unit, period, value, accession, form, filed_on)


def values_for(facts: list[Fact], *items: str, reference: FiscalYearReference = REFERENCE) -> list[LineItemValue]:
    return quarterly_values(facts=facts, expressions_by_item={item: EXPRESSIONS[item] for item in items},
                            reference=reference)


def quarter(facts: list[Fact], item: str, *, fiscal_year: int, fiscal_quarter: int) -> LineItemValue:
    [value] = [v for v in values_for(facts, item)
               if v.line_item == item and (v.fiscal_year, v.fiscal_quarter) == (fiscal_year, fiscal_quarter)]
    return value


def by_item(values: list[LineItemValue]) -> dict[str, LineItemValue]:
    return {value.line_item: value for value in values}


def quarter_value(item: str, fiscal_year: int, fiscal_quarter: int, end: str, value: float | None) -> LineItemValue:
    status = "resolved" if value is not None else "unmapped"
    return LineItemValue(item, "Q", fiscal_year, fiscal_quarter, day(end), value, status, EXPRESSIONS[item], "")


def annual_value(item: str, fiscal_year: int, end: str, value: float) -> LineItemValue:
    return LineItemValue(item, "FY", fiscal_year, None, day(end), value, "resolved", EXPRESSIONS[item], "")


QUARTER_ENDS_2025 = ((1, "2025-03-31"), (2, "2025-06-30"), (3, "2025-09-30"), (4, "2025-12-31"))

Q4_FACTS = [
    fact(REVENUE, "2025-01-01", "2025-09-30", 70.0),
    fact(REVENUE, "2025-01-01", "2025-12-31", 100.0, form="10-K"),
]

CASH_AT_LATEST_QUARTER = 44.0

FOUR_QUARTERS = [
    *(quarter_value("revenue", 2025, n, end, v) for (n, end), v in zip(QUARTER_ENDS_2025, (10.0, 11.0, 12.0, 13.0))),
    *(quarter_value("cash", 2025, n, end, v)
      for (n, end), v in zip(QUARTER_ENDS_2025, (41.0, 42.0, 43.0, CASH_AT_LATEST_QUARTER))),
]

ANNUAL = [
    annual_value("revenue", 2025, "2025-12-31", 50.0),
    annual_value("cash", 2025, "2025-12-31", CASH_AT_LATEST_QUARTER),
]


def test_fourth_quarter_is_the_year_minus_nine_months():
    assert quarter(Q4_FACTS, "revenue", fiscal_year=2025, fiscal_quarter=4).value == 100.0 - 70.0


def test_trailing_twelve_months_sums_four_quarters_of_a_flow_and_takes_the_latest_balance():
    ttm = by_item(trailing_twelve_months(FOUR_QUARTERS, ANNUAL))
    assert ttm["revenue"].value == 10.0 + 11.0 + 12.0 + 13.0 and ttm["cash"].value == CASH_AT_LATEST_QUARTER


CALENDAR_2024 = (
    ("2024-01-01", "2024-03-31", "10-Q"),
    ("2024-04-01", "2024-06-30", "10-Q"),
    ("2024-07-01", "2024-09-30", "10-Q"),
    ("2024-01-01", "2024-12-31", "10-K"),
)


def reported_2024(concept: str, values, unit: str = "USD") -> list[Fact]:
    return [fact(concept, start, end, value, form=form, unit=unit)
            for (start, end, form), value in zip(CALENDAR_2024, values) if value is not None]


def calendar_2024_facts(diluted_shares=(10.0, 10.0, 10.0, 10.0)) -> list[Fact]:
    cash = [fact(CASH, None, end, value, form=form)
            for end, value, form in (("2023-12-31", 4.0, "10-Q"), ("2024-03-31", 5.0, "10-Q"),
                                     ("2024-06-30", 6.0, "10-Q"), ("2024-09-30", 7.0, "10-Q"),
                                     ("2024-12-31", 8.0, "10-K"))]
    return [
        fact(REVENUE, "2023-01-01", "2023-12-31", 90.0, form="10-K"),
        *reported_2024(REVENUE, (10.0, 20.0, 30.0, 100.0)),
        *reported_2024(CFO, (11.0, 21.0, 31.0, 100.0)),
        *reported_2024(SHARES, diluted_shares, unit="shares"),
        *cash,
    ]


def calendar_2024_ttm(facts: list[Fact]) -> dict[str, LineItemValue]:
    quarters = values_for(facts, "revenue", "cfo", "diluted_shares", "cash")
    return by_item(trailing_twelve_months(quarters, []))


def test_fourth_quarter_subtracts_three_standalone_quarters_when_no_nine_month_total_exists():
    facts = calendar_2024_facts()
    assert quarter(facts, "revenue", fiscal_year=2024, fiscal_quarter=4).value == 100.0 - 60.0
    assert quarter(facts, "cfo", fiscal_year=2024, fiscal_quarter=4).value == 100.0 - 63.0


def test_trailing_twelve_months_of_a_calendar_year_equals_the_year():
    ttm = calendar_2024_ttm(calendar_2024_facts())
    assert ttm["revenue"].value == 100.0 and ttm["revenue"].status == "computed"
    assert ttm["diluted_shares"].value == pytest.approx(10.0)
    assert (ttm["revenue"].fiscal_year, ttm["revenue"].fiscal_quarter, ttm["revenue"].period_end) == (
        2024, 4, day("2024-12-31"))


def test_fourth_quarter_diluted_shares_are_the_year_less_the_weighted_earlier_quarters():
    facts = calendar_2024_facts(diluted_shares=(10.0, 8.0, 6.0, 7.5))
    fourth = quarter(facts, "diluted_shares", fiscal_year=2024, fiscal_quarter=4)
    assert fourth.value == pytest.approx((7.5 * 366 - (10.0 * 91 + 8.0 * 91 + 6.0 * 92)) / 92)


def test_trailing_diluted_shares_are_weighted_by_quarter_length_not_the_latest_quarter():
    ttm = calendar_2024_ttm(calendar_2024_facts(diluted_shares=(10.0, 9.0, 8.0, 8.75)))
    assert ttm["diluted_shares"].value == pytest.approx(8.75)


@pytest.mark.parametrize("second_quarter_shares", [None, 0.0])
def test_missing_or_non_positive_diluted_shares_leave_the_trailing_value_unmapped(second_quarter_shares):
    facts = calendar_2024_facts(diluted_shares=(10.0, second_quarter_shares, 6.0, 7.5))
    second = [v for v in values_for(facts, "revenue", "diluted_shares", "cash")
              if (v.line_item, v.fiscal_quarter) == ("diluted_shares", 2)]
    assert [(v.value, v.status) for v in second] == [(None, "unmapped")]
    shares = calendar_2024_ttm(facts)["diluted_shares"]
    assert (shares.value, shares.status) == (None, "unmapped")


def test_quarterly_debt_reads_the_mapped_carrying_amount_not_the_fair_value_tag():
    ends = (("2024-03-31", "10-Q"), ("2024-06-30", "10-Q"), ("2024-09-30", "10-Q"), ("2024-12-31", "10-K"))

    def instants(concept: str, values) -> list[Fact]:
        return [fact(concept, None, end, value, form=form) for (end, form), value in zip(ends, values)]

    facts = [*reported_2024(REVENUE, (10.0, 20.0, 30.0, 100.0)),
             *instants("us-gaap:LongTermDebtNoncurrent", (3.0, 4.0, 5.0, 6.0)),
             *instants("us-gaap:LongTermDebtCurrent", (1.0, 1.0, 1.0, 2.0)),
             *instants("us-gaap:LongTermDebt", (5.0, 6.0, 7.0, 8.0))]
    quarters = values_for(facts, "revenue", "long_term_debt", "current_debt")
    fourth = by_item(v for v in quarters if v.fiscal_quarter == 4)
    assert fourth["long_term_debt"].value == 6.0 and fourth["current_debt"].value == 2.0
    assert by_item(trailing_twelve_months(quarters, []))["long_term_debt"].value == 6.0


def reported_in_two_filings(concept: str, start: str, end: str, value: float, unit: str = "USD") -> list[Fact]:
    form = "10-K" if (day(end) - day(start)).days > 300 else "10-Q"
    year = day(end).year
    return [fact(concept, start, end, value, form=form, unit=unit, accession=f"{form}-{year}",
                 filed=f"{year + 1}-02-07" if form == "10-K" else None),
            fact(concept, start, end, value, form=form, unit=unit, accession=f"{form}-{year + 1}",
                 filed=f"{year + 2}-02-06" if form == "10-K" else f"{year + 1}-{day(end).month + 1:02d}-01")]


def comparative_facts() -> list[Fact]:
    revenue_2024 = (("2024-01-01", "2024-03-31", 143313.0), ("2024-04-01", "2024-06-30", 147977.0),
                    ("2024-01-01", "2024-06-30", 291290.0), ("2024-07-01", "2024-09-30", 158877.0),
                    ("2024-01-01", "2024-09-30", 450167.0), ("2024-01-01", "2024-12-31", 637959.0))
    revenue_2025 = (("2025-01-01", "2025-03-31", 155667.0), ("2025-04-01", "2025-06-30", 167702.0),
                    ("2025-01-01", "2025-06-30", 323369.0), ("2025-07-01", "2025-09-30", 180169.0),
                    ("2025-01-01", "2025-09-30", 503538.0))
    cfo_2024 = (("2024-01-01", "2024-03-31", 10.0), ("2024-01-01", "2024-06-30", 25.0),
                ("2024-01-01", "2024-09-30", 45.0), ("2024-01-01", "2024-12-31", 70.0))
    cfo_2025 = (("2025-01-01", "2025-03-31", 12.0), ("2025-01-01", "2025-06-30", 30.0),
                ("2025-01-01", "2025-09-30", 50.0))
    shares_2024 = (("2024-01-01", "2024-03-31", 100.0), ("2024-04-01", "2024-06-30", 100.0),
                   ("2024-07-01", "2024-09-30", 100.0), ("2024-01-01", "2024-12-31", 100.0))
    shares_2025 = (("2025-01-01", "2025-03-31", 90.0), ("2025-04-01", "2025-06-30", 90.0),
                   ("2025-07-01", "2025-09-30", 90.0))
    facts = []
    for concept, unit, prior, current in ((REVENUE, "USD", revenue_2024, revenue_2025),
                                          (CFO, "USD", cfo_2024, cfo_2025),
                                          (SHARES, "shares", shares_2024, shares_2025)):
        facts += [f for start, end, value in prior for f in reported_in_two_filings(concept, start, end, value, unit)]
        facts += [fact(concept, start, end, value, unit=unit, accession="10-Q-2025") for start, end, value in current]
    return facts


def test_prior_year_fourth_quarter_subtracts_its_own_nine_months_not_the_comparative_filings():
    quarters = values_for(comparative_facts(), "revenue", "cfo", "diluted_shares")
    fourth = by_item(v for v in quarters if (v.fiscal_year, v.fiscal_quarter) == (2024, 4))
    assert fourth["revenue"].value == 637959 - 450167
    assert fourth["cfo"].value == 70 - 45
    assert fourth["diluted_shares"].value == pytest.approx(100.0)

    ttm = by_item(trailing_twelve_months(quarters, []))
    assert (ttm["revenue"].fiscal_year, ttm["revenue"].fiscal_quarter) == (2025, 3)
    assert ttm["revenue"].value == 187792 + 155667 + 167702 + 180169
    assert ttm["cfo"].value == 25 + 12 + 18 + 20
    assert ttm["diluted_shares"].value == pytest.approx((100 * 92 + 90 * 273) / 365)


def test_cash_flow_reported_only_year_to_date_gives_middle_quarters_by_subtraction():
    reported = (("2025-03-31", 12.0), ("2025-06-30", 30.0), ("2025-09-30", 50.0))
    facts = [*(fact(CFO, "2025-01-01", end, value) for end, value in reported),
             *(fact(CASH, None, end, 1.0) for end, _ in reported)]
    cfo = [(v.fiscal_quarter, v.value) for v in values_for(facts, "cfo", "cash") if v.line_item == "cfo"]
    assert cfo == [(1, 12.0), (2, 30.0 - 12.0), (3, 50.0 - 30.0)]


def test_a_formula_is_evaluated_within_one_quarter():
    facts = [fact(REVENUE, "2025-01-01", "2025-03-31", 100.0), fact(COST, "2025-01-01", "2025-03-31", 60.0),
             fact(REVENUE, "2025-04-01", "2025-06-30", 120.0), fact(COST, "2025-04-01", "2025-06-30", 70.0)]
    result = quarterly_values(facts=facts, expressions_by_item={"gross_profit": f"{REVENUE} - {COST}"},
                              reference=REFERENCE)
    assert [(v.fiscal_quarter, v.value, v.status) for v in result] == [(1, 40.0, "computed"), (2, 50.0, "computed")]


def test_a_formula_missing_one_concept_in_a_quarter_is_unmapped_never_a_partial_sum():
    facts = [fact(REVENUE, "2025-01-01", "2025-03-31", 100.0)]
    [value] = quarterly_values(facts=facts, expressions_by_item={"gross_profit": f"{REVENUE} - {COST}"},
                               reference=REFERENCE)
    assert (value.value, value.status, value.detail) == (None, "unmapped", f"no quarterly value for {COST}")


def test_a_single_tag_resolves_and_values_come_in_item_then_quarter_order():
    facts = [fact(REVENUE, "2025-01-01", "2025-03-31", 10.0), fact(REVENUE, "2025-04-01", "2025-06-30", 11.0),
             fact(CASH, None, "2025-03-31", 5.0), fact(CASH, None, "2025-06-30", 6.0)]
    result = values_for(facts, "revenue", "cash")
    assert [(v.line_item, v.period_type, v.period_end, v.value, v.status, v.expression) for v in result] == [
        ("revenue", "Q", day("2025-03-31"), 10.0, "resolved", REVENUE),
        ("revenue", "Q", day("2025-06-30"), 11.0, "resolved", REVENUE),
        ("cash", "Q", day("2025-03-31"), 5.0, "resolved", CASH),
        ("cash", "Q", day("2025-06-30"), 6.0, "resolved", CASH),
    ]


def test_only_the_most_recent_quarter_ends_are_kept():
    facts = [fact(REVENUE, str(day(end) - timedelta(days=90)), end, 1.0)
             for end in ("2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30")]
    result = quarterly_values(facts=facts, expressions_by_item={"revenue": REVENUE}, reference=REFERENCE, quarters=2)
    assert [v.period_end for v in result] == [day("2025-06-30"), day("2025-09-30")]


def test_a_restated_quarter_takes_the_later_filed_value():
    facts = [fact(REVENUE, "2025-01-01", "2025-03-31", 100.0, filed="2025-05-01", accession="Q1-2025"),
             fact(REVENUE, "2025-01-01", "2025-03-31", 95.0, filed="2026-05-01", accession="Q1-2026")]
    assert quarter(facts, "revenue", fiscal_year=2025, fiscal_quarter=1).value == 95.0


def test_quarters_of_a_june_fiscal_year_are_numbered_from_july():
    facts = [fact(REVENUE, start, end, 1.0, form=form)
             for start, end, form in (("2024-07-01", "2025-06-30", "10-K"), ("2025-07-01", "2025-09-30", "10-Q"),
                                      ("2025-10-01", "2025-12-31", "10-Q"), ("2026-01-01", "2026-03-31", "10-Q"))]
    result = values_for(facts, "revenue", reference=reference_at("2025-06-30"))
    assert [(v.period_end, v.fiscal_year, v.fiscal_quarter) for v in result] == [
        (day("2025-06-30"), 2025, 4), (day("2025-09-30"), 2026, 1),
        (day("2025-12-31"), 2026, 2), (day("2026-03-31"), 2026, 3),
    ]


def test_trailing_twelve_months_with_three_valued_quarters_is_unmapped():
    three = [quarter_value("revenue", 2025, n, end, v)
             for (n, end), v in zip(QUARTER_ENDS_2025, (10.0, None, 12.0, 13.0))]
    revenue = by_item(trailing_twelve_months(three, []))["revenue"]
    assert (revenue.value, revenue.status, revenue.detail) == (None, "unmapped", "fewer than four quarters with a value")


def test_a_fourth_quarter_trailing_value_falls_back_to_the_fiscal_year_when_a_quarter_is_missing():
    three = [quarter_value("revenue", 2025, n, end, v)
             for (n, end), v in zip(QUARTER_ENDS_2025, (10.0, None, 12.0, 13.0))]
    revenue = by_item(trailing_twelve_months(three, ANNUAL))["revenue"]
    assert (revenue.period_type, revenue.value) == ("TTM", 50.0)


def test_an_instant_on_a_date_no_period_ends_on_creates_no_quarter():
    facts = [fact(REVENUE, "2025-07-01", "2025-09-30", 10.0), fact(CASH, None, "2025-09-30", 5.0),
             fact(CASH, None, "2025-10-24", 6.0)]
    assert [(v.line_item, v.period_end) for v in values_for(facts, "revenue", "cash")] == [
        ("revenue", day("2025-09-30")), ("cash", day("2025-09-30"))]


def test_two_ends_in_one_fiscal_quarter_keep_the_one_more_periods_end_on():
    facts = [fact(REVENUE, "2025-07-01", "2025-09-30", 10.0), fact(CFO, "2025-07-01", "2025-09-30", 3.0),
             fact(CFO, "2025-07-01", "2025-09-25", 2.0)]
    result = values_for(facts, "revenue", "cfo")
    assert [(v.line_item, v.fiscal_quarter, v.period_end) for v in result] == [
        ("revenue", 3, day("2025-09-30")), ("cfo", 3, day("2025-09-30"))]


def test_two_ends_in_one_fiscal_quarter_with_as_many_periods_keep_the_later():
    facts = [fact(REVENUE, "2025-07-01", "2025-09-30", 10.0), fact(REVENUE, "2025-07-01", "2025-09-25", 9.0)]
    assert [v.period_end for v in values_for(facts, "revenue")] == [day("2025-09-30")]


def test_dates_from_concepts_outside_the_expressions_are_not_quarter_ends():
    facts = [fact(REVENUE, "2025-07-01", "2025-09-30", 10.0), fact(COST, "2025-07-01", "2025-10-03", 6.0)]
    assert [v.period_end for v in values_for(facts, "revenue")] == [day("2025-09-30")]


def test_trailing_diluted_shares_need_the_quarter_end_before_the_window_to_weigh_days():
    shares = [LineItemValue("diluted_shares", "Q", 2025, n, day(end), 10.0, "resolved", SHARES, "")
              for n, end in QUARTER_ENDS_2025]
    result = by_item(trailing_twelve_months(shares, []))["diluted_shares"]
    assert (result.value, result.status) == (None, "unmapped")


def fiscal_calendar(year_ends: tuple[str, ...], quarter_ends: tuple[str, ...]) -> list[Fact]:
    years = [fact(REVENUE, str(day(end) - timedelta(days=363)), end, 1.0, form="10-K") for end in year_ends]
    ends = sorted(day(end) for end in (*year_ends, *quarter_ends))
    starts = [ends[0] - timedelta(days=90), *(end + timedelta(days=1) for end in ends[:-1])]
    quarters = [fact(REVENUE, str(start), str(end), 1.0) for start, end in zip(starts, ends) if str(end) in quarter_ends]
    return [*years, *quarters]


def labels(facts: list[Fact], reference: str) -> list[tuple[date, int, int]]:
    return [(v.period_end, v.fiscal_year, v.fiscal_quarter)
            for v in values_for(facts, "revenue", reference=reference_at(reference))]


def test_a_twelve_twelve_twelve_sixteen_week_calendar_numbers_every_quarter():
    facts = fiscal_calendar(("2024-09-01", "2025-08-31"), ("2024-11-24", "2025-02-16", "2025-05-11"))
    assert labels(facts, "2025-08-31")[1:] == [
        (day("2024-11-24"), 2025, 1), (day("2025-02-16"), 2025, 2),
        (day("2025-05-11"), 2025, 3), (day("2025-08-31"), 2025, 4),
    ]


def test_a_sixteen_week_first_quarter_calendar_numbers_every_quarter():
    facts = fiscal_calendar(("2024-02-03", "2025-02-01"), ("2024-05-25", "2024-08-17", "2024-11-09"))
    year = reference_at("2025-02-01").label
    assert labels(facts, "2025-02-01")[1:] == [
        (day("2024-05-25"), year, 1), (day("2024-08-17"), year, 2),
        (day("2024-11-09"), year, 3), (day("2025-02-01"), year, 4),
    ]


def test_quarters_of_a_53_week_year_belong_to_that_year():
    facts = fiscal_calendar(("2022-09-24", "2023-09-30"), ("2022-12-31", "2023-04-01", "2023-07-01"))
    assert labels(facts, "2023-09-30")[1:] == [
        (day("2022-12-31"), 2023, 1), (day("2023-04-01"), 2023, 2),
        (day("2023-07-01"), 2023, 3), (day("2023-09-30"), 2023, 4),
    ]


def test_a_quarter_after_the_last_filed_year_end_opens_the_next_fiscal_year():
    facts = fiscal_calendar(("2026-05-31",), ("2026-08-31",))
    assert labels(facts, "2026-05-31") == [(day("2026-05-31"), 2026, 4), (day("2026-08-31"), 2027, 1)]


def test_quarters_take_the_companys_name_for_the_fiscal_year():
    facts = [fact(REVENUE, "2025-02-02", "2026-01-31", 400.0, form="10-K"),
             fact(REVENUE, "2026-02-01", "2026-05-23", 120.0)]
    result = values_for(facts, "revenue", reference=FiscalYearReference(day("2026-01-31"), 2025))
    assert [(v.period_end, v.fiscal_year, v.fiscal_quarter) for v in result] == [
        (day("2026-01-31"), 2025, 4), (day("2026-05-23"), 2026, 1)]


def test_trailing_twelve_months_spans_uneven_quarters():
    standalone = (("2024-09-02", "2024-11-24"), ("2024-11-25", "2025-02-16"), ("2025-02-17", "2025-05-11"))
    facts = [*(fact(REVENUE, start, end, 60.0) for start, end in standalone),
             fact(REVENUE, "2024-09-02", "2025-08-31", 260.0, form="10-K"),
             fact(REVENUE, "2023-09-04", "2024-09-01", 200.0, form="10-K")]
    quarters = quarterly_values(facts=facts, expressions_by_item={"revenue": REVENUE},
                                reference=reference_at("2025-08-31"))
    revenue = by_item(trailing_twelve_months(quarters, []))["revenue"]
    assert (revenue.value, revenue.status) == (260.0, "computed")


def test_a_fourth_quarter_from_the_year_less_nine_months_is_computed_and_says_so():
    fourth = quarter(Q4_FACTS, "revenue", fiscal_year=2025, fiscal_quarter=4)
    assert (fourth.status, fourth.detail) == ("computed", "full year minus the first nine months")


def test_a_fourth_quarter_from_the_year_less_three_quarters_is_computed_and_says_so():
    facts = calendar_2024_facts(diluted_shares=(10.0, 8.0, 6.0, 7.5))
    for item in ("revenue", "diluted_shares"):
        fourth = quarter(facts, item, fiscal_year=2024, fiscal_quarter=4)
        assert (fourth.status, fourth.detail) == ("computed", "full year minus the first three quarters")


def test_a_quarter_from_year_to_date_totals_is_computed_and_a_reported_quarter_resolved():
    reported = (("2025-03-31", 12.0), ("2025-06-30", 30.0), ("2025-09-30", 50.0))
    facts = [fact(CFO, "2025-01-01", end, value) for end, value in reported]
    cfo = [(v.fiscal_quarter, v.status, v.detail) for v in values_for(facts, "cfo")]
    assert cfo == [(1, "resolved", ""), (2, "computed", "year to date minus earlier quarters"),
                   (3, "computed", "year to date minus earlier quarters")]


def test_a_formula_over_a_derived_quarter_carries_the_derivation():
    facts = [*Q4_FACTS, fact(COST, "2025-10-01", "2025-12-31", 20.0)]
    [fourth] = [v for v in quarterly_values(facts=facts, expressions_by_item={"gross_profit": f"{REVENUE} - {COST}"},
                                            reference=REFERENCE) if v.fiscal_quarter == 4]
    assert (fourth.value, fourth.status, fourth.detail) == (10.0, "computed", "full year minus the first nine months")


def diluted_window(counts: tuple[float, float, float, float]) -> list[LineItemValue]:
    before = LineItemValue("diluted_shares", "Q", 2024, 4, day("2024-12-31"), counts[0], "resolved", SHARES, "")
    return [before, *(LineItemValue("diluted_shares", "Q", 2025, n, day(end), count, "resolved", SHARES, "")
                      for (n, end), count in zip(QUARTER_ENDS_2025, counts))]


def test_a_derived_fourth_quarter_uses_figures_of_one_vintage():
    facts = [fact(REVENUE, "2024-01-01", "2024-12-31", 1000.0, form="10-K", filed="2025-02-20"),
             fact(REVENUE, "2024-01-01", "2024-09-30", 700.0, filed="2024-11-05"),
             fact(REVENUE, "2024-01-01", "2024-09-30", 720.0, filed="2025-11-04")]
    assert quarter(facts, "revenue", fiscal_year=2024, fiscal_quarter=4).value == 300.0

    restated_year = fact(REVENUE, "2024-01-01", "2024-12-31", 1030.0, form="10-K", filed="2026-02-19")
    assert quarter([*facts, restated_year], "revenue", fiscal_year=2024, fiscal_quarter=4).value == 310.0


def year_2024(value: float, filed: str) -> Fact:
    return fact(REVENUE, "2024-01-01", "2024-12-31", value, form="10-K", filed=filed, accession=f"10-K-{filed}")


def nine_months_2024(value: float, filed: str) -> Fact:
    return fact(REVENUE, "2024-01-01", "2024-09-30", value, filed=filed, accession=f"10-Q-{filed}")


def quarter_2024(start: str, end: str, value: float, filed: str) -> Fact:
    return fact(REVENUE, start, end, value, filed=filed, accession=f"10-Q-{filed}")


FIRST_REPORTED_2024 = [
    quarter_2024("2024-01-01", "2024-03-31", 100.0, "2024-05-01"),
    quarter_2024("2024-04-01", "2024-06-30", 100.0, "2024-08-01"),
    quarter_2024("2024-07-01", "2024-09-30", 100.0, "2024-11-01"),
    year_2024(400.0, "2025-02-15"),
]
NINE_MONTHS_2024 = nine_months_2024(300.0, "2024-11-01")
NINE_MONTHS_RESTATED = nine_months_2024(270.0, "2025-11-01")
NINE_MONTHS_RESTATED_AFTER_THE_ANNUAL_REPORT = nine_months_2024(270.0, "2026-05-01")
YEAR_RESTATED = year_2024(360.0, "2026-02-15")
YEAR_REPEATED = year_2024(400.0, "2026-02-15")
YEAR_RESTATED_AGAIN = year_2024(350.0, "2027-02-15")
YEAR_RESTATED_IN_2027 = year_2024(360.0, "2027-02-15")
Q3_REFILED = quarter_2024("2024-07-01", "2024-09-30", 90.0, "2025-11-01")
ALL_QUARTERS_REFILED = [quarter_2024("2024-01-01", "2024-03-31", 90.0, "2025-05-01"),
                        quarter_2024("2024-04-01", "2024-06-30", 90.0, "2025-08-01"), Q3_REFILED]

NINE_MONTHS = "full year minus the first nine months"
THREE_QUARTERS = "full year minus the first three quarters"
FIRST_REPORTED = "both as first reported; the year was later restated"
RESTATED_BY_2026 = "both as restated by 2026-02-15; the year was later restated again"


def fourth_quarter_2024(facts: list[Fact]) -> tuple[float | None, str, str]:
    fourth = quarter(facts, "revenue", fiscal_year=2024, fiscal_quarter=4)
    return fourth.value, fourth.status, fourth.detail


@pytest.mark.parametrize(("later_filings", "value", "detail"), [
    pytest.param([], 100.0, NINE_MONTHS, id="never restated"),
    pytest.param([YEAR_RESTATED], 100.0, f"{NINE_MONTHS}, {FIRST_REPORTED}", id="only the year restated"),
    pytest.param([NINE_MONTHS_RESTATED, YEAR_RESTATED], 90.0, NINE_MONTHS, id="both restated"),
    pytest.param([NINE_MONTHS_RESTATED, YEAR_REPEATED], 130.0, NINE_MONTHS, id="the year only repeated"),
    pytest.param([YEAR_RESTATED, YEAR_RESTATED_AGAIN], 100.0, f"{NINE_MONTHS}, {FIRST_REPORTED}",
                 id="year restated twice, nine months never"),
    pytest.param([NINE_MONTHS_RESTATED, YEAR_RESTATED, YEAR_RESTATED_AGAIN], 90.0,
                 f"{NINE_MONTHS}, {RESTATED_BY_2026}", id="nine months belong to the first restatement"),
    pytest.param([YEAR_REPEATED, YEAR_RESTATED_IN_2027], 100.0, f"{NINE_MONTHS}, {FIRST_REPORTED}",
                 id="year repeated, then restated"),
    pytest.param([YEAR_RESTATED, NINE_MONTHS_RESTATED_AFTER_THE_ANNUAL_REPORT], 100.0,
                 f"{NINE_MONTHS}, {FIRST_REPORTED}", id="nine months restated after the restating annual report"),
])
def test_a_fourth_quarter_takes_the_latest_year_and_nine_months_that_belong_together(later_filings, value, detail):
    facts = [*FIRST_REPORTED_2024, NINE_MONTHS_2024, *later_filings]
    assert fourth_quarter_2024(facts) == (value, "computed", detail)


@pytest.mark.parametrize(("refiled", "value", "detail"), [
    pytest.param([], 100.0, f"{THREE_QUARTERS}, {FIRST_REPORTED}", id="no quarter re-filed"),
    pytest.param([Q3_REFILED], 100.0, f"{THREE_QUARTERS}, {FIRST_REPORTED}", id="only the third quarter re-filed"),
    pytest.param(ALL_QUARTERS_REFILED, 90.0, THREE_QUARTERS, id="all three quarters re-filed"),
])
def test_only_three_re_filed_quarters_are_a_restated_set(refiled, value, detail):
    assert fourth_quarter_2024([*FIRST_REPORTED_2024, *refiled, YEAR_RESTATED]) == (value, "computed", detail)


def test_nine_months_first_filed_after_the_years_own_annual_report_pair_with_the_restatement_they_came_with():
    facts = [year_2024(400.0, "2025-02-15"), NINE_MONTHS_RESTATED, YEAR_RESTATED, YEAR_RESTATED_AGAIN]
    assert fourth_quarter_2024(facts) == (90.0, "computed", f"{NINE_MONTHS}, {RESTATED_BY_2026}")


def share_quarter(start: str, end: str, value: float, filed: str) -> Fact:
    return fact(SHARES, start, end, value, filed=filed, unit="shares")


def test_trailing_shares_are_on_one_basis_after_a_3_for_2_split():
    facts = [share_quarter("2024-07-01", "2024-09-30", 100.0, "2024-11-01"),
             share_quarter("2024-10-01", "2024-12-31", 100.0, "2025-02-01"),
             share_quarter("2025-01-01", "2025-03-31", 100.0, "2025-05-01"),
             share_quarter("2025-04-01", "2025-06-30", 100.0, "2025-08-01"),
             share_quarter("2024-07-01", "2024-09-30", 150.0, "2025-11-01"),
             share_quarter("2025-07-01", "2025-09-30", 150.0, "2025-11-01"),
             share_quarter("2025-10-01", "2025-12-31", 150.0, "2026-02-01")]
    quarters = values_for(facts, "diluted_shares")
    restated = {v.fiscal_quarter: (v.status, v.detail) for v in quarters if v.fiscal_year == 2025}
    assert restated[1] == restated[2] == ("computed", "restated for a 3-for-2 split")
    assert restated[3] == restated[4] == ("resolved", "")

    shares = by_item(trailing_twelve_months(quarters, []))["diluted_shares"]
    assert (shares.value, shares.status) == (pytest.approx(150.0), "computed")


FIVE_QUARTERS = (("2024-10-01", "2024-12-31"), ("2025-01-01", "2025-03-31"), ("2025-04-01", "2025-06-30"),
                 ("2025-07-01", "2025-09-30"), ("2025-10-01", "2025-12-31"))
MIXED_BASIS_DETAIL = "the quarterly share counts differ by half or more and may not be on one share basis"


def issuance(after: float) -> list[Fact]:
    return [share_quarter(start, end, value, str(day(end) + timedelta(days=35)))
            for (start, end), value in zip(FIVE_QUARTERS, (100.0, 100.0, 100.0, after, after))]


def test_a_share_issuance_is_not_a_split():
    quarters = values_for(issuance(140.0), "diluted_shares")
    assert all("split" not in v.detail for v in quarters)

    shares = by_item(trailing_twelve_months(quarters, []))["diluted_shares"]
    assert (shares.status, shares.detail) == ("computed", "duration-weighted average of four quarters")
    assert shares.value == pytest.approx((100.0 * 90 + 100.0 * 91 + 140.0 * 92 + 140.0 * 92) / 365)


@pytest.mark.parametrize("after", [150.0, 160.0, 66.0])
def test_trailing_shares_are_empty_when_the_quarterly_counts_differ_by_half_or_more(after):
    quarters = values_for(issuance(after), "diluted_shares")
    assert all(v.value is not None and "split" not in v.detail for v in quarters)

    shares = by_item(trailing_twelve_months(quarters, []))["diluted_shares"]
    assert (shares.value, shares.status, shares.detail) == (None, "unmapped", MIXED_BASIS_DETAIL)


OTHER_SHARE_TAG = "us-gaap:WeightedAverageNumberOfShareOutstandingBasicAndDiluted"


def test_quarterly_shares_under_another_tag_are_restated_from_that_tags_split():
    reported = (*zip(FIVE_QUARTERS[:3], (100e6, 100e6, 100e6)), (FIVE_QUARTERS[3], 1000e6))
    facts = [fact(OTHER_SHARE_TAG, start, end, value, unit="shares", filed=str(day(end) + timedelta(days=35)))
             for (start, end), value in reported]
    facts += [fact(OTHER_SHARE_TAG, "2024-07-01", "2024-09-30", 100e6, unit="shares", filed="2024-11-04"),
              fact(OTHER_SHARE_TAG, "2024-07-01", "2024-09-30", 1000e6, unit="shares", filed="2025-11-04")]
    quarters = quarterly_values(facts=facts, expressions_by_item={"diluted_shares": OTHER_SHARE_TAG},
                                reference=reference_at("2024-12-31"))
    assert [v.value for v in quarters] == [1000e6] * 5
    assert [v.detail for v in quarters[1:4]] == ["restated for a 10-for-1 split"] * 3

    shares = by_item(trailing_twelve_months(quarters, []))["diluted_shares"]
    assert (shares.value, shares.status) == (pytest.approx(1000e6), "computed")


def test_a_split_shown_by_comparatives_in_whole_millions_restates_nothing_twice():
    facts = [share_quarter("2024-01-01", "2024-03-31", 21e6, "2024-05-01"),
             share_quarter("2024-04-01", "2024-06-30", 21e6, "2024-08-01"),
             share_quarter("2024-01-01", "2024-06-30", 22e6, "2024-08-01"),
             share_quarter("2024-07-01", "2024-09-30", 22e6, "2024-11-01"),
             fact(SHARES, "2024-01-01", "2024-12-31", 22e6, form="10-K", filed="2025-02-15", unit="shares"),
             share_quarter("2025-01-01", "2025-03-31", 22e6, "2025-05-01"),
             share_quarter("2025-04-01", "2025-06-30", 44e6, "2025-08-01"),
             share_quarter("2025-01-01", "2025-06-30", 44e6, "2025-08-01"),
             share_quarter("2024-04-01", "2024-06-30", 43e6, "2025-08-01"),
             share_quarter("2024-01-01", "2024-06-30", 44e6, "2025-08-01"),
             share_quarter("2025-07-01", "2025-09-30", 44e6, "2025-11-01"),
             share_quarter("2024-07-01", "2024-09-30", 44e6, "2025-11-01")]
    quarters = values_for(facts, "diluted_shares", reference=reference_at("2024-12-31"))
    shares = {(v.fiscal_year, v.fiscal_quarter): (v.value, v.detail) for v in quarters}
    assert shares[(2024, 1)] == (42e6, "restated for a 2-for-1 split")
    assert shares[(2024, 2)] == (43e6, "") and shares[(2024, 3)] == (44e6, "")
    assert shares[(2025, 1)] == (44e6, "restated for a 2-for-1 split")
    assert shares[(2025, 2)] == (44e6, "") and shares[(2025, 3)] == (44e6, "")

    trailing = by_item(trailing_twelve_months(quarters, []))["diluted_shares"]
    assert (trailing.status, trailing.detail) == ("computed", "duration-weighted average of four quarters")
    assert 44e6 <= trailing.value < 45e6


def test_a_fourth_quarter_ignores_a_standalone_quarter_restated_after_the_annual_figure():
    facts = [*calendar_2024_facts(diluted_shares=(10.0, 8.0, 6.0, 7.5)),
             fact(SHARES, "2024-07-01", "2024-09-30", 6.6, filed="2025-11-04", unit="shares")]
    assert quarter(facts, "diluted_shares", fiscal_year=2024, fiscal_quarter=3).value == 6.6
    fourth = quarter(facts, "diluted_shares", fiscal_year=2024, fiscal_quarter=4)
    assert fourth.value == pytest.approx((7.5 * 366 - (10.0 * 91 + 8.0 * 91 + 6.0 * 92)) / 92)


def test_buybacks_inside_the_trailing_window_still_give_trailing_shares():
    shares = by_item(trailing_twelve_months(diluted_window((100.0, 98.0, 96.0, 94.0)), []))["diluted_shares"]
    assert shares.status == "computed"
    assert shares.value == pytest.approx((100.0 * 90 + 98.0 * 91 + 96.0 * 92 + 94.0 * 92) / 365)


MOVED_TO_MARCH = FiscalYearReference(day("2023-03-31"), 2023, since=day("2023-03-31"),
                                     earlier=FiscalYearReference(day("2021-12-31"), 2021))


def test_quarters_on_each_side_of_a_year_end_change_are_numbered_in_their_own_year():
    ends = [("2021-07-01", "2021-09-30"), ("2021-10-01", "2021-12-31"), ("2022-01-01", "2022-03-31"),
            ("2022-04-01", "2022-06-30"), ("2022-07-01", "2022-09-30")]
    facts = [
        fact(REVENUE, "2021-01-01", "2021-12-31", 40.0, form="10-K"),
        fact(REVENUE, "2022-04-01", "2023-03-31", 44.0, form="10-K"),
        *(fact(REVENUE, start, end, 10.0) for start, end in ends),
    ]

    named = {value.period_end.isoformat(): (value.fiscal_year, value.fiscal_quarter)
             for value in values_for(facts, "revenue", reference=MOVED_TO_MARCH) if value.value is not None}

    assert named["2021-09-30"] == (2021, 3)
    assert named["2021-12-31"] == (2021, 4)
    assert "2022-03-31" not in named
    assert (named["2022-06-30"], named["2022-09-30"]) == ((2023, 1), (2023, 2))


def test_a_quarter_before_the_move_is_numbered_from_the_year_end_of_its_own_time():
    facts = [
        fact(REVENUE, "2021-07-01", "2021-09-30", 10.0),
        fact(REVENUE, "2022-04-01", "2023-03-31", 44.0, form="10-K"),
    ]

    [value] = [v for v in values_for(facts, "revenue", reference=MOVED_TO_MARCH) if v.period_end == day("2021-09-30")]

    assert (value.fiscal_year, value.fiscal_quarter) == (2021, 3)


JUNE_TO_DECEMBER = [
    ("2018-12-29", "2019-03-29", 2019, 3), ("2019-03-30", "2019-06-28", 2019, 4),
    ("2020-01-04", "2020-04-03", 2020, 1), ("2020-04-04", "2020-07-03", 2020, 2),
    ("2020-07-04", "2020-10-02", 2020, 3), ("2020-10-03", "2021-01-01", 2020, 4),
]


def moved_quarters(item: str, values: list[float], periods=JUNE_TO_DECEMBER):
    quarters = [quarter_value(item, year, number, end, value) for (_, end, year, number), value in zip(periods, values)]
    return quarters, [fact(EXPRESSIONS[item], start, end, value) for (start, end, *_), value in zip(periods, values)]


def test_the_first_quarter_after_a_transition_weighs_its_own_days():
    quarters, facts = moved_quarters("diluted_shares", [119.0, 118.0, 220.0, 217.0, 215.0, 212.0])

    [trailing] = trailing_twelve_months(quarters, [], facts)

    assert trailing.value == pytest.approx(216.0)


def test_quarters_on_both_sides_of_a_transition_are_never_summed():
    periods = [("2021-04-01", "2021-06-30", 2021, 2), ("2021-07-01", "2021-09-30", 2021, 3),
               ("2021-10-01", "2021-12-31", 2021, 4), ("2022-04-01", "2022-06-30", 2022, 1)]
    quarters, facts = moved_quarters("revenue", [10.0] * 4, periods)

    [trailing] = trailing_twelve_months(quarters, [], facts)

    assert (trailing.value, trailing.status) == (None, "unmapped")
    assert trailing.detail == "the four latest quarters are not twelve months in a row"


MAY_THEN_SEPTEMBER = [
    ("2025-06-01", "2025-08-31", 2026, 1), ("2025-09-01", "2025-11-30", 2026, 2),
    ("2025-12-01", "2026-02-28", 2026, 3), ("2026-03-01", "2026-05-31", 2026, 4),
    ("2026-07-01", "2026-09-30", 2027, 1),
]


def trailing_after_a_missing_month(*a_year_earlier: Fact) -> LineItemValue:
    quarters, facts = moved_quarters("revenue", [20.0, 21.0, 22.0, 23.0, 24.0], MAY_THEN_SEPTEMBER)
    facts += [
        fact(REVENUE, "2025-06-01", "2026-05-31", 86.0, form="10-K", filed="2026-07-20", accession="year"),
        fact(REVENUE, "2026-06-01", "2026-09-30", 31.0, filed="2026-10-28", accession="new"),
        *a_year_earlier,
    ]
    [trailing] = trailing_twelve_months(quarters, [], facts)
    return trailing


def four_months_of_2025(value: float, filed: str, accession: str) -> Fact:
    return fact(REVENUE, "2025-06-01", "2025-09-30", value, filed=filed, accession=accession)


def test_a_month_between_two_quarters_is_counted_by_rolling_the_last_year_forward():
    trailing = trailing_after_a_missing_month(
        four_months_of_2025(27.0, "2025-10-28", "old"), four_months_of_2025(27.0, "2026-10-28", "new"))

    assert (trailing.value, trailing.status) == (90.0, "computed")
    assert trailing.detail == "last fiscal year plus the year to date, minus the year to date a year earlier"


@pytest.mark.parametrize("a_year_earlier", [
    pytest.param([], id="never filed"),
    pytest.param([four_months_of_2025(27.0, "2026-10-28", "new")], id="first filed after the annual report"),
    pytest.param([four_months_of_2025(27.0, "2025-10-28", "old")], id="not filed beside the year to date"),
    pytest.param([four_months_of_2025(27.0, "2025-10-28", "old"), four_months_of_2025(25.0, "2026-10-28", "new")],
                 id="recast after the annual report"),
])
def test_the_last_year_is_not_rolled_forward_on_two_bases(a_year_earlier):
    trailing = trailing_after_a_missing_month(*a_year_earlier)

    assert (trailing.value, trailing.status) == (None, "unmapped")
    assert trailing.detail == "the four latest quarters are not twelve months in a row"


def test_a_missing_quarter_is_named_as_the_reason():
    quarters, facts = moved_quarters("revenue", [21.0, 22.0, 23.0, 24.0], MAY_THEN_SEPTEMBER[1:])

    [trailing] = trailing_twelve_months(quarters[1:], [], facts)

    assert (trailing.value, trailing.detail) == (None, "fewer than four quarters with a value")


@pytest.mark.parametrize("ends", [
    pytest.param(("2024-12-28", "2025-03-22", "2025-06-14", "2025-09-06", "2026-01-03"), id="12, 12, 12 and 17 weeks"),
    pytest.param(("2016-03-19", "2016-06-11", "2016-09-03", "2016-12-31", "2017-03-31"), id="weeks, then calendar quarters"),
])
def test_uneven_quarters_that_follow_on_are_summed(ends):
    names = [(2024, 4), (2025, 1), (2025, 2), (2025, 3), (2025, 4)]
    quarters = [quarter_value("revenue", year, number, end, 10.0) for (year, number), end in zip(names, ends)]

    [trailing] = trailing_twelve_months(quarters, [])

    assert (trailing.value, trailing.detail) == (40.0, "sum of four quarters")


def test_a_note_about_part_of_a_quarter_leaves_trailing_shares_as_they_are():
    ends = [("2025-02-01", "2025-04-30", 2025, 4), ("2025-05-01", "2025-07-31", 2026, 1),
            ("2025-08-01", "2025-10-31", 2026, 2), ("2025-11-01", "2026-01-31", 2026, 3),
            ("2026-02-01", "2026-04-30", 2026, 4)]
    quarters, facts = moved_quarters("diluted_shares", [113.0] * 5, ends)
    facts.append(fact(REVENUE, "2025-05-14", "2025-07-31", 3.0))

    [trailing] = trailing_twelve_months(quarters, [], facts)

    assert trailing.value == pytest.approx(113.0)


def test_four_months_to_date_are_not_the_value_of_a_three_month_quarter():
    facts = [
        fact(REVENUE, "2025-06-01", "2026-05-31", 86.0, form="10-K"),
        fact(REVENUE, "2026-07-01", "2026-09-30", 24.0),
        fact(REVENUE, "2026-06-01", "2026-09-30", 31.0),
        fact(CFO, "2025-06-01", "2026-05-31", 9.0, form="10-K"),
        fact(CFO, "2026-06-01", "2026-09-30", 2.5),
    ]

    found = values_for(facts, "revenue", "cfo", reference=reference_at("2026-05-31"))

    assert {v.line_item: v.value for v in found if v.period_end == day("2026-09-30")} == {"revenue": 24.0, "cfo": None}


def test_a_quarter_of_the_years_own_calendar_is_not_displaced_by_a_later_comparative():
    facts = [
        fact(REVENUE, "2025-06-01", "2026-05-31", 86.0, form="10-K"),
        fact(REVENUE, "2025-06-01", "2025-08-31", 20.0),
        fact(REVENUE, "2026-07-01", "2026-09-30", 24.0),
        fact(REVENUE, "2025-07-01", "2025-09-30", 19.0, filed="2026-10-28"),
        fact(REVENUE, "2025-06-01", "2025-09-30", 27.0, filed="2026-10-28"),
    ]

    found = values_for(facts, "revenue", reference=reference_at("2026-05-31"))

    assert [(v.period_end, v.value) for v in found if (v.fiscal_year, v.fiscal_quarter) == (2026, 1)] == [
        (day("2025-08-31"), 20.0)]


def test_a_comparative_on_the_years_own_calendar_displaces_a_quarter_of_another_calendar():
    facts = [
        fact(REVENUE, "2017-04-02", "2018-03-31", 86.0, form="10-K"),
        fact(REVENUE, "2017-03-01", "2017-05-31", 5.0),
        fact(REVENUE, "2017-04-02", "2017-07-01", 20.0, filed="2018-08-10"),
    ]

    found = values_for(facts, "revenue", reference=reference_at("2018-03-31"))

    assert [(v.period_end, v.value) for v in found if v.fiscal_quarter == 1] == [(day("2017-07-01"), 20.0)]


def test_months_to_date_beyond_a_quarter_are_not_the_value_of_a_first_quarter():
    facts = [
        fact(REVENUE, "2019-06-29", "2020-07-03", 80.0, form="10-K"),
        fact(REVENUE, "2020-07-04", "2020-10-02", 20.0),
        fact(CFO, "2020-01-04", "2020-10-02", 60.0),
    ]

    found = values_for(facts, "revenue", "cfo", reference=reference_at("2020-07-03"))

    assert {v.line_item: v.value for v in found if v.fiscal_quarter == 1} == {"revenue": 20.0, "cfo": None}


def test_a_later_end_that_fewer_lines_report_never_replaces_a_quarter():
    facts = [
        fact(REVENUE, "2015-12-27", "2016-12-31", 86.0, form="10-K"),
        fact(REVENUE, "2015-12-27", "2016-03-19", 20.0),
        fact(CFO, "2015-12-27", "2016-03-19", 6.0),
        fact(REVENUE, "2016-01-01", "2016-03-31", 19.0),
    ]

    found = values_for(facts, "revenue", "cfo", reference=reference_at("2016-12-31"))

    assert {(v.line_item, v.period_end, v.value) for v in found if v.fiscal_quarter == 1} == {
        ("revenue", day("2016-03-19"), 20.0), ("cfo", day("2016-03-19"), 6.0)}

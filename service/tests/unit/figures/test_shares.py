from datetime import date

import pytest

from solidus.figures.annual import AnnualFacts, fiscal_year_reference
from solidus.figures.shares import (
    _cover_page_counts,
    cover_page_shares,
    split_adjusted,
    split_events,
    split_refusal,
    SplitEvent,
)
from solidus.kernel.records import Fact, Filing, LineItemValue, Period, Split

REVENUE = "us-gaap:Revenues"
DILUTED = "us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding"
COVER = "dei:EntityCommonStockSharesOutstanding"


def day(text: str) -> date:
    return date.fromisoformat(text)


def annual_fact(concept: str, fiscal_year: int, value: float, *, filed: str,
                unit: str = "USD", form: str = "10-K") -> Fact:
    period = Period(date(fiscal_year, 1, 1), date(fiscal_year, 12, 31))
    return Fact(concept, unit, period, value, f"A-{filed}", form, day(filed))


def instant_fact(concept: str, end: str, value: float, *, filed: str, unit: str = "shares",
                 form: str = "10-K") -> Fact:
    return Fact(concept, unit, Period(None, day(end)), value, f"A-{filed}", form, day(filed))


def quarter_fact(concept: str, start: str, end: str, value: float, *, filed: str, form: str = "10-Q") -> Fact:
    return Fact(concept, "shares", Period(day(start), day(end)), value, f"A-{filed}", form, day(filed))


def share_value(line_item: str, fiscal_year: int, end: str, value: float | None, *,
                period_type: str = "FY", fiscal_quarter: int | None = None,
                expression: str = DILUTED, detail: str = "") -> LineItemValue:
    status = "resolved" if value is not None else "unmapped"
    return LineItemValue(line_item, period_type, fiscal_year, fiscal_quarter, day(end), value, status,
                         expression, detail)


def by_year(values: list[LineItemValue], line_item: str) -> dict[int, LineItemValue]:
    return {v.fiscal_year: v for v in values if v.line_item == line_item and v.period_type == "FY"}


TEN_FOR_ONE_FACTS = [
    annual_fact(REVENUE, 2024, 39_000_966_000, filed="2025-01-27"),
    annual_fact(REVENUE, 2025, 45_000_000_000, filed="2026-01-23"),
    annual_fact(DILUTED, 2024, 439_260_800, filed="2025-01-27", unit="shares"),
    annual_fact(DILUTED, 2024, 4_392_608_000, filed="2026-01-23", unit="shares"),
    annual_fact(DILUTED, 2025, 4_343_863_000, filed="2026-01-23", unit="shares"),
    instant_fact(COVER, "2024-12-31", 427_757_100, filed="2025-01-27"),
    instant_fact(COVER, "2025-12-31", 4_222_162_150, filed="2026-01-23"),
]


def test_a_year_last_reported_before_a_split_is_restated_onto_the_current_basis():
    facts = [
        annual_fact(DILUTED, 2023, 100.0, filed="2024-02-01", unit="shares"),
        annual_fact(DILUTED, 2024, 110.0, filed="2025-02-01", unit="shares"),
        annual_fact(DILUTED, 2024, 440.0, filed="2026-02-01", unit="shares"),
        annual_fact(DILUTED, 2025, 450.0, filed="2026-02-01", unit="shares"),
    ]
    values = [share_value("diluted_shares", 2023, "2023-12-31", 100.0),
              share_value("diluted_shares", 2024, "2024-12-31", 440.0),
              share_value("diluted_shares", 2025, "2025-12-31", 450.0)]

    adjusted = by_year(split_adjusted(values, facts, fiscal_year_reference(facts)), "diluted_shares")

    assert adjusted[2023].value == 400.0
    assert (adjusted[2023].status, adjusted[2023].detail) == ("computed", "restated for a 4-for-1 split")
    assert adjusted[2024] == values[1]
    assert adjusted[2025] == values[2]


def test_restated_share_counts_win_over_the_original_filing():
    facts = [
        annual_fact(DILUTED, 2024, 4_392_600_000, filed="2026-01-23", unit="shares"),
        annual_fact(DILUTED, 2024, 439_260_000, filed="2025-01-27", unit="shares"),
    ]
    value = share_value("diluted_shares", 2024, "2024-12-31", 4_392_600_000)

    assert split_adjusted([value], facts, fiscal_year_reference(facts)) == [value]


def test_cover_page_shares_are_restated_onto_the_current_split_base():
    annual = AnnualFacts(TEN_FOR_ONE_FACTS, years=10)
    values = [
        share_value("diluted_shares", 2024, "2024-12-31", 4_392_608_000),
        share_value("diluted_shares", 2025, "2025-12-31", 4_343_863_000),
        *cover_page_shares(TEN_FOR_ONE_FACTS, annual),
    ]

    adjusted = split_adjusted(values, TEN_FOR_ONE_FACTS, fiscal_year_reference(TEN_FOR_ONE_FACTS))
    shares_outstanding = by_year(adjusted, "shares_outstanding")

    assert shares_outstanding[2024].value == pytest.approx(4_277_571_000)
    assert shares_outstanding[2024].detail == "as of 2024-12-31; restated for a 10-for-1 split"
    assert shares_outstanding[2024].status == "computed"
    assert shares_outstanding[2025].value == 4_222_162_150
    assert (shares_outstanding[2025].status, shares_outstanding[2025].detail) == ("resolved", "as of 2025-12-31")
    assert by_year(adjusted, "diluted_shares")[2024].value == 4_392_608_000


def test_a_reverse_split_is_described_as_one_for_n():
    facts = [
        annual_fact(DILUTED, 2024, 1000.0, filed="2025-02-01", unit="shares"),
        annual_fact(DILUTED, 2024, 100.0, filed="2026-02-01", unit="shares"),
        annual_fact(DILUTED, 2023, 900.0, filed="2024-02-01", unit="shares"),
    ]
    value = share_value("diluted_shares", 2023, "2023-12-31", 900.0)

    [adjusted] = split_adjusted([value], facts, fiscal_year_reference(facts))

    assert adjusted.value == pytest.approx(90.0)
    assert (adjusted.status, adjusted.detail) == ("computed", "restated for a 1-for-10 split")


def test_a_restatement_within_the_tolerance_is_not_a_split():
    facts = [
        annual_fact(DILUTED, 2024, 100.0, filed="2025-02-01", unit="shares"),
        annual_fact(DILUTED, 2024, 115.0, filed="2026-02-01", unit="shares"),
        annual_fact(DILUTED, 2023, 95.0, filed="2024-02-01", unit="shares"),
    ]
    value = share_value("diluted_shares", 2023, "2023-12-31", 95.0)

    assert split_adjusted([value], facts, fiscal_year_reference(facts)) == [value]


def test_quarterly_share_counts_are_left_as_reported():
    facts = [
        annual_fact(DILUTED, 2024, 110.0, filed="2025-02-01", unit="shares"),
        annual_fact(DILUTED, 2024, 220.0, filed="2026-02-01", unit="shares"),
        quarter_fact(DILUTED, "2024-07-01", "2024-09-30", 105.0, filed="2024-11-01"),
    ]
    value = share_value("diluted_shares", 2024, "2024-09-30", 105.0, period_type="Q", fiscal_quarter=3)

    assert split_adjusted([value], facts, fiscal_year_reference(facts)) == [value]


def test_one_split_seen_in_several_later_reports_is_one_event():
    facts = [
        quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 10.0, filed="2024-05-01"),
        quarter_fact(DILUTED, "2024-04-01", "2024-06-30", 10.0, filed="2024-08-01"),
        quarter_fact(DILUTED, "2024-07-01", "2024-09-30", 10.0, filed="2024-11-01"),
        quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 100.0, filed="2025-05-01"),
        quarter_fact(DILUTED, "2024-04-01", "2024-06-30", 100.0, filed="2025-08-01"),
        quarter_fact(DILUTED, "2024-07-01", "2024-09-30", 100.0, filed="2025-11-01"),
    ]

    assert split_events(facts) == [SplitEvent(day("2025-05-01"), 10.0)]


def test_two_splits_are_two_events_and_a_report_spanning_both_is_explained():
    facts = [
        annual_fact(DILUTED, 2023, 100.0, filed="2024-02-01", unit="shares"),
        quarter_fact(DILUTED, "2023-01-01", "2023-03-31", 25.0, filed="2023-05-01"),
        quarter_fact(DILUTED, "2023-04-01", "2023-06-30", 25.0, filed="2023-08-01"),
        quarter_fact(DILUTED, "2023-01-01", "2023-03-31", 50.0, filed="2024-05-01"),
        quarter_fact(DILUTED, "2023-04-01", "2023-06-30", 150.0, filed="2024-08-01"),
        annual_fact(DILUTED, 2023, 600.0, filed="2025-02-01", unit="shares"),
    ]

    assert split_events(facts) == [SplitEvent(day("2024-05-01"), 2.0), SplitEvent(day("2024-08-01"), 3.0)]


def test_annual_figures_are_restated_once_when_quarterly_reports_show_the_split_first():
    facts = [
        annual_fact(DILUTED, 2023, 90.0, filed="2024-02-01", unit="shares"),
        annual_fact(DILUTED, 2023, 90.0, filed="2025-02-01", unit="shares"),
        annual_fact(DILUTED, 2024, 100.0, filed="2025-02-01", unit="shares"),
        quarter_fact(DILUTED, "2024-04-01", "2024-06-30", 25.0, filed="2024-08-01"),
        quarter_fact(DILUTED, "2024-04-01", "2024-06-30", 100.0, filed="2025-08-01"),
        annual_fact(DILUTED, 2024, 400.0, filed="2026-02-01", unit="shares"),
        annual_fact(DILUTED, 2025, 420.0, filed="2026-02-01", unit="shares"),
    ]
    values = [share_value("diluted_shares", 2023, "2023-12-31", 90.0),
              share_value("diluted_shares", 2024, "2024-12-31", 400.0),
              share_value("diluted_shares", 2025, "2025-12-31", 420.0)]

    adjusted = by_year(split_adjusted(values, facts, fiscal_year_reference(facts)), "diluted_shares")

    assert split_events(facts) == [SplitEvent(day("2025-08-01"), 4.0)]
    assert (adjusted[2023].value, adjusted[2023].status, adjusted[2023].detail) == (
        360.0, "computed", "restated for a 4-for-1 split")
    assert adjusted[2024] == values[1]
    assert adjusted[2025] == values[2]


QUARTERS_2024 = (("2024-01-01", "2024-03-31"), ("2024-04-01", "2024-06-30"),
                 ("2024-07-01", "2024-09-30"), ("2024-10-01", "2024-12-31"))


def comparatives_restated_in_one_report(ratios: tuple[float, ...]) -> list[Fact]:
    facts = []
    for (start, end), ratio in zip(QUARTERS_2024, ratios):
        originally_filed = str(day(end).replace(day=28))
        facts += [quarter_fact(DILUTED, start, end, 100.0, filed=originally_filed),
                  quarter_fact(DILUTED, start, end, 100.0 * ratio, filed="2025-05-01")]
    return facts


@pytest.mark.parametrize("ratios", [(1.0, 1.3, 1.0), (1.3, 1.0, 1.0), (1.0, 1.0, 1.3)])
def test_one_comparative_off_by_a_third_among_correct_ones_is_not_a_split(ratios):
    assert split_events(comparatives_restated_in_one_report(ratios)) == []


@pytest.mark.parametrize("ratios", [(1.22, 1.0, 1.0), (1.0, 1.0, 1.22)])
def test_one_comparative_off_by_a_fifth_leaves_the_annual_figure_unchanged(ratios):
    facts = [*comparatives_restated_in_one_report(ratios),
             annual_fact(DILUTED, 2023, 100.0, filed="2024-02-01", unit="shares")]
    value = share_value("diluted_shares", 2023, "2023-12-31", 100.0)

    assert split_events(facts) == []
    assert split_adjusted([value], facts, fiscal_year_reference(facts)) == [value]


def test_a_rounded_comparative_does_not_set_the_split_ratio():
    facts = comparatives_restated_in_one_report((9.5, 10.0, 10.0, 10.0))

    assert split_events(facts) == [SplitEvent(day("2025-05-01"), 10.0)]


@pytest.mark.parametrize("ratios", [(1.0, 1.5), (9.5, 10.0), (1.0, 10.0)])
def test_two_comparatives_that_disagree_are_not_a_split(ratios):
    facts = [*comparatives_restated_in_one_report(ratios),
             annual_fact(DILUTED, 2023, 100.0, filed="2024-02-01", unit="shares")]
    value = share_value("diluted_shares", 2023, "2023-12-31", 100.0)

    assert split_events(facts) == []
    [adjusted] = split_adjusted([value], facts, fiscal_year_reference(facts))
    assert (adjusted.value, adjusted.status, adjusted.detail) == (100.0, "resolved", "")


def test_two_comparatives_that_both_say_ten_are_a_ten_for_one_split():
    facts = comparatives_restated_in_one_report((9.99, 10.01))

    assert split_events(facts) == [SplitEvent(day("2025-05-01"), 10.0)]


def test_splits_that_multiply_to_one_within_rounding_restate_nothing():
    facts = [
        annual_fact(DILUTED, 2022, 110.0, filed="2023-02-01", unit="shares"),
        quarter_fact(DILUTED, "2023-01-01", "2023-03-31", 110.0, filed="2023-05-01"),
        quarter_fact(DILUTED, "2023-01-01", "2023-03-31", 30.0, filed="2024-05-01"),
        quarter_fact(DILUTED, "2023-04-01", "2023-06-30", 110.0, filed="2023-08-01"),
        quarter_fact(DILUTED, "2023-04-01", "2023-06-30", 30.0, filed="2024-08-01"),
        quarter_fact(DILUTED, "2023-04-01", "2023-06-30", 110.0, filed="2025-08-01"),
    ]
    value = share_value("diluted_shares", 2022, "2022-12-31", 110.0)

    assert [event.ratio for event in split_events(facts)] == [3 / 11, 11 / 3]
    assert split_adjusted([value], facts, fiscal_year_reference(facts)) == [value]


def test_comparatives_in_whole_millions_that_round_differently_are_one_split_at_that_report():
    facts = [
        quarter_fact(DILUTED, "2024-04-01", "2024-06-30", 21e6, filed="2024-08-01"),
        quarter_fact(DILUTED, "2024-01-01", "2024-06-30", 22e6, filed="2024-08-01"),
        quarter_fact(DILUTED, "2024-07-01", "2024-09-30", 22e6, filed="2024-11-01"),
        quarter_fact(DILUTED, "2024-04-01", "2024-06-30", 43e6, filed="2025-08-01"),
        quarter_fact(DILUTED, "2024-01-01", "2024-06-30", 44e6, filed="2025-08-01"),
        quarter_fact(DILUTED, "2024-07-01", "2024-09-30", 44e6, filed="2025-11-01"),
    ]

    assert split_events(facts) == [SplitEvent(day("2025-08-01"), 2.0)]


def test_a_reverse_split_beyond_one_for_twenty_keeps_its_own_ratio():
    facts = [
        annual_fact(DILUTED, 2022, 250e6, filed="2023-02-01", unit="shares"),
        annual_fact(DILUTED, 2023, 260e6, filed="2024-02-01", unit="shares"),
        annual_fact(DILUTED, 2023, 10.4e6, filed="2025-02-01", unit="shares"),
    ]
    value = share_value("diluted_shares", 2022, "2022-12-31", 250e6)

    [adjusted] = split_adjusted([value], facts, fiscal_year_reference(facts))

    assert split_events(facts) == [SplitEvent(day("2025-02-01"), 1 / 25)]
    assert (adjusted.value, adjusted.detail) == (10e6, "restated for a 1-for-25 split")


def test_one_coarse_comparative_sets_the_split_shaped_ratio_it_is_nearest_to():
    facts = [quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 43e6, filed="2024-05-01"),
             quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 434e6, filed="2025-05-01")]

    assert split_events(facts) == [SplitEvent(day("2025-05-01"), 10.0)]


@pytest.mark.parametrize("restated, ratio", [(150.0, 1.5), (125.0, 1.25), (133.4, 4 / 3), (20.0, 1 / 5), (66.6, 2 / 3)])
def test_a_ratio_snaps_to_a_fraction_with_a_small_denominator(restated, ratio):
    facts = [quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 100.0, filed="2024-05-01"),
             quarter_fact(DILUTED, "2024-01-01", "2024-03-31", restated, filed="2025-05-01")]

    assert split_events(facts) == [SplitEvent(day("2025-05-01"), ratio)]


@pytest.mark.parametrize("restated", [145.0, 190.0, 52.6, 25_000.0, 0.3])
def test_a_ratio_that_is_not_within_three_percent_of_a_split_shape_is_not_a_split(restated):
    facts = [quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 100.0, filed="2024-05-01"),
             quarter_fact(DILUTED, "2024-01-01", "2024-03-31", restated, filed="2025-05-01")]

    assert split_events(facts) == []


def test_a_comparative_that_fits_no_split_shape_still_counts_against_a_majority():
    assert split_events(comparatives_restated_in_one_report((2.0, 1.9))) == []
    assert split_events(comparatives_restated_in_one_report((2.0, 1.9, 2.0))) == [
        SplitEvent(day("2025-05-01"), 2.0)]


@pytest.mark.parametrize("form", ["10-K/A", "10-Q/A", "8-K"])
def test_an_amended_report_never_adds_a_split(form):
    facts = [quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 100.0, filed="2024-05-01"),
             quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 200.0, filed="2025-05-01", form=form)]

    assert split_events(facts) == []


OTHER_SHARE_TAG = "us-gaap:WeightedAverageNumberOfShareOutstandingBasicAndDiluted"


def test_a_split_is_found_from_the_tag_the_line_item_uses():
    facts = [
        annual_fact(OTHER_SHARE_TAG, 2023, 100.0, filed="2024-02-01", unit="shares"),
        annual_fact(OTHER_SHARE_TAG, 2024, 110.0, filed="2025-02-01", unit="shares"),
        annual_fact(OTHER_SHARE_TAG, 2024, 1100.0, filed="2026-02-01", unit="shares"),
        annual_fact(OTHER_SHARE_TAG, 2025, 1150.0, filed="2026-02-01", unit="shares"),
    ]
    values = [share_value("diluted_shares", 2023, "2023-12-31", 100.0, expression=OTHER_SHARE_TAG),
              share_value("diluted_shares", 2024, "2024-12-31", 1100.0, expression=OTHER_SHARE_TAG),
              share_value("diluted_shares", 2025, "2025-12-31", 1150.0, expression=OTHER_SHARE_TAG)]

    adjusted = by_year(split_adjusted(values, facts, fiscal_year_reference(facts)), "diluted_shares")

    assert split_events(facts) == []
    assert split_events(facts, [OTHER_SHARE_TAG]) == [SplitEvent(day("2026-02-01"), 10.0)]
    assert (adjusted[2023].value, adjusted[2023].detail) == (1000.0, "restated for a 10-for-1 split")
    assert adjusted[2024] == values[1]


def test_two_tags_reporting_one_period_are_not_a_restatement():
    facts = [quarter_fact(DILUTED, "2024-01-01", "2024-03-31", 100.0, filed="2024-05-01"),
             quarter_fact(OTHER_SHARE_TAG, "2024-01-01", "2024-03-31", 200.0, filed="2025-05-01")]

    assert split_events(facts, [DILUTED, OTHER_SHARE_TAG]) == []


def test_each_year_is_restated_from_the_last_report_of_its_own_tag():
    facts = [
        annual_fact(DILUTED, 2023, 100.0, filed="2024-02-01", unit="shares"),
        annual_fact(OTHER_SHARE_TAG, 2023, 400.0, filed="2026-02-01", unit="shares"),
        annual_fact(OTHER_SHARE_TAG, 2024, 110.0, filed="2025-02-01", unit="shares"),
        annual_fact(OTHER_SHARE_TAG, 2024, 440.0, filed="2026-02-01", unit="shares"),
    ]
    values = [share_value("diluted_shares", 2023, "2023-12-31", 100.0),
              share_value("diluted_shares", 2024, "2024-12-31", 440.0, expression=OTHER_SHARE_TAG)]

    adjusted = by_year(split_adjusted(values, facts, fiscal_year_reference(facts)), "diluted_shares")

    assert (adjusted[2023].value, adjusted[2023].detail) == (400.0, "restated for a 4-for-1 split")
    assert adjusted[2024] == values[1]


def test_a_sum_of_tags_last_reported_on_different_share_bases_is_stored_empty():
    facts = [
        annual_fact(DILUTED, 2023, 100.0, filed="2024-02-01", unit="shares"),
        annual_fact(OTHER_SHARE_TAG, 2023, 30.0, filed="2024-02-01", unit="shares"),
        annual_fact(OTHER_SHARE_TAG, 2023, 60.0, filed="2025-02-01", unit="shares"),
    ]
    both = f"{DILUTED} + {OTHER_SHARE_TAG}"
    value = share_value("diluted_shares", 2023, "2023-12-31", 160.0, expression=both)

    [adjusted] = split_adjusted([value], facts, fiscal_year_reference(facts))

    assert (adjusted.value, adjusted.status, adjusted.expression) == (None, "unmapped", both)
    assert adjusted.detail == "its tags were last reported on different share bases"


def test_values_other_than_share_counts_and_missing_values_are_unchanged():
    revenue = LineItemValue("revenue", "FY", 2024, None, day("2024-12-31"), 39e9, "resolved", REVENUE, "")
    missing = share_value("diluted_shares", 2024, "2024-12-31", None)
    facts = [*TEN_FOR_ONE_FACTS, annual_fact(REVENUE, 2024, 10.0, filed="2027-01-01")]

    assert split_adjusted([revenue, missing], facts, fiscal_year_reference(facts)) == [revenue, missing]


def test_cover_page_count_dated_after_the_year_end_is_matched_to_that_fiscal_year():
    facts = [
        annual_fact(REVENUE, 2023, 1.0, filed="2024-02-01"),
        annual_fact(REVENUE, 2024, 1.0, filed="2025-02-01"),
        instant_fact(COVER, "2024-02-20", 1_000.0, filed="2024-02-21"),
        instant_fact(COVER, "2025-02-18", 990.0, filed="2025-02-19"),
    ]

    shares = by_year(cover_page_shares(facts, AnnualFacts(facts, years=10)), "shares_outstanding")

    assert shares[2023] == LineItemValue("shares_outstanding", "FY", 2023, None, day("2023-12-31"), 1_000.0,
                                         "resolved", COVER, "as of 2024-02-20")
    assert shares[2024].value == 990.0
    assert shares[2024].detail == "as of 2025-02-18"


def test_cover_page_shares_use_the_instant_nearest_the_fiscal_year_end():
    facts = [
        Fact(REVENUE, "USD", Period(day("2021-09-26"), day("2022-09-24")), 1.0, "A", "10-K", day("2022-10-28")),
        Fact(REVENUE, "USD", Period(day("2023-10-01"), day("2024-09-28")), 1.0, "B", "10-K", day("2024-11-01")),
        instant_fact(COVER, "2022-10-14", 15_908_118_000, filed="2022-10-28"),
        instant_fact(COVER, "2022-11-30", 15_000_000_000, filed="2022-12-01"),
        instant_fact(COVER, "2024-10-18", 15_115_823_000, filed="2024-11-01"),
    ]

    shares = by_year(cover_page_shares(facts, AnnualFacts(facts, years=10)), "shares_outstanding")

    assert (shares[2022].value, shares[2022].detail) == (15_908_118_000, "as of 2022-10-14")
    assert (shares[2024].value, shares[2024].detail) == (15_115_823_000, "as of 2024-10-18")


def test_cover_page_prefers_an_instant_at_or_after_the_fiscal_year_end():
    facts = [
        Fact(REVENUE, "USD", Period(day("2023-07-01"), day("2024-06-30")), 1.0, "A", "10-K", day("2024-08-20")),
        instant_fact(COVER, "2024-06-15", 111.0, filed="2024-08-20"),
        instant_fact(COVER, "2024-08-15", 222.0, filed="2024-08-20"),
    ]

    [shares] = cover_page_shares(facts, AnnualFacts(facts, years=10))

    assert (shares.value, shares.detail) == (222.0, "as of 2024-08-15")


def test_a_cover_page_instant_before_the_year_end_wins_when_nothing_follows_it():
    facts = [
        annual_fact(REVENUE, 2024, 1.0, filed="2025-02-01"),
        instant_fact(COVER, "2024-12-15", 333.0, filed="2025-02-01"),
    ]

    [shares] = cover_page_shares(facts, AnnualFacts(facts, years=10))

    assert (shares.value, shares.detail) == (333.0, "as of 2024-12-15")


def test_one_cover_page_instant_is_never_assigned_to_two_fiscal_years():
    facts = [instant_fact(COVER, "2024-04-10", 999.0, filed="2024-04-10")]

    counts = _cover_page_counts(facts, {2023: day("2024-01-31"), 2024: day("2024-03-31")})

    assert {year: count.value for year, count in counts.items()} == {2024: 999.0}


def test_the_newest_filing_of_a_cover_page_instant_wins():
    facts = [
        annual_fact(REVENUE, 2024, 1.0, filed="2025-02-01"),
        instant_fact(COVER, "2025-02-10", 500.0, filed="2025-02-11"),
        instant_fact(COVER, "2025-02-10", 505.0, filed="2025-03-01", form="10-K/A"),
    ]

    [shares] = cover_page_shares(facts, AnnualFacts(facts, years=10))

    assert shares.value == 505.0


def test_a_year_without_a_cover_page_count_is_unmapped():
    facts = [
        annual_fact(REVENUE, 2023, 1.0, filed="2024-02-01"),
        annual_fact(REVENUE, 2024, 1.0, filed="2025-02-01"),
        instant_fact(COVER, "2025-02-18", 990.0, filed="2025-02-19"),
        instant_fact(COVER, "2023-05-01", 1_000.0, filed="2023-05-02", form="10-Q"),
    ]

    shares = by_year(cover_page_shares(facts, AnnualFacts(facts, years=10)), "shares_outstanding")

    assert shares[2023] == LineItemValue("shares_outstanding", "FY", 2023, None, day("2023-12-31"), None,
                                         "unmapped", COVER, "no cover-page share count")
    assert shares[2024].value == 990.0


SHARES_OF_2026 = share_value("diluted_shares", 2026, "2026-12-31", 100.0)
SPLIT_REFUSAL = ("MINI's share count for FY2026 is from before the share split of 2027-06-01; "
                 "collect again after the next quarterly filing")


def filed(form: str, on: str) -> Filing:
    return Filing(f"A-{on}", form, day(on), day("2026-12-31"), "report.htm", "")


@pytest.mark.parametrize("shares, split_day, expected", [
    (SHARES_OF_2026, "2027-06-01", SPLIT_REFUSAL),
    (SHARES_OF_2026, "2027-02-01", None),
    (share_value("diluted_shares", 2026, "2026-12-31", 200.0, detail="restated for a 2-for-1 split"),
     "2027-06-01", None),
])
def test_a_share_count_is_refused_when_a_split_follows_its_first_annual_report(shares, split_day, expected):
    filings = [filed("10-K", "2027-02-10"), filed("10-K/A", "2027-07-01")]

    assert split_refusal("MINI", shares, [Split(day(split_day), 2.0)], filings) == expected


def test_without_an_annual_report_a_split_after_the_period_end_refuses_the_share_count():
    splits = [Split(day("2027-09-01"), 3.0), Split(day("2027-06-01"), 2.0)]

    assert split_refusal("MINI", SHARES_OF_2026, splits, [filed("10-Q", "2027-08-01")]) == SPLIT_REFUSAL

from datetime import date, timedelta

import pytest

from solidus.figures.annual import AnnualFacts
from solidus.figures.fiscal_years import a_year_before, fiscal_year_reference
from solidus.kernel.facade import YearEndChange
from solidus.kernel.records import Fact, Period

CONCEPTS = tuple(f"us-gaap:Line{number}" for number in range(8))


def year(end: str, *, start: str | None = None, accession: str = "", form="10-K", lines=len(CONCEPTS)):
    last = date.fromisoformat(end)
    first = date.fromisoformat(start) if start else last - timedelta(days=364)
    return lambda filed: [Fact(concept, "USD", Period(first, last), 1.0, accession or f"A-{filed}", form, filed)
                          for concept in CONCEPTS[:lines]]


def report(filed: str, *years, form="10-K"):
    day = date.fromisoformat(filed)
    return [Fact(f.concept, f.unit, f.period, f.value, f.accession, form, f.filed) for each in years for f in each(day)]


def instant(end: str, filed: str):
    return Fact("us-gaap:Equity", "USD", Period(None, date.fromisoformat(end)), 1.0, "A-instant", "10-K",
                date.fromisoformat(filed))


def ends(annual: AnnualFacts) -> dict[int, str]:
    return {year: annual.period_end(year).isoformat() for year in annual.fiscal_years}


MOVED_TO_MARCH = [
    *report("2021-02-24", year("2020-12-31"), year("2019-12-31")),
    *report("2022-02-23", year("2021-12-31"), year("2020-12-31"), year("2019-12-31")),
    *report("2023-05-24", year("2023-03-31", start="2022-04-01"), year("2021-12-31"), year("2020-12-31")),
    *report("2024-05-29", year("2024-03-31"), year("2023-03-31", start="2022-04-01"), year("2021-12-31")),
]


def test_the_years_on_both_sides_of_a_move_are_full_years_under_their_own_names():
    annual = AnnualFacts(MOVED_TO_MARCH, years=10)
    assert ends(annual) == {2019: "2019-12-31", 2020: "2020-12-31", 2021: "2021-12-31",
                            2023: "2023-03-31", 2024: "2024-03-31"}
    assert annual.year_end_changes() == [YearEndChange(2021, date(2021, 12, 31), 2023, date(2022, 4, 1), date(2023, 3, 31))]
    assert (annual.year_before(2024), annual.year_before(2023), annual.year_before(2021)) == (2023, None, 2020)


def test_a_balance_at_the_new_year_end_makes_no_year_before_the_move():
    facts = [*MOVED_TO_MARCH, instant("2022-03-31", "2023-05-24"), instant("2020-03-31", "2021-02-24")]
    assert ends(AnnualFacts(facts, years=10)) == ends(AnnualFacts(MOVED_TO_MARCH, years=10))


def test_a_move_outside_the_years_shown_is_no_change():
    assert AnnualFacts(MOVED_TO_MARCH, years=2).year_end_changes() == []


def test_a_recast_calendar_year_never_takes_the_place_of_a_reported_year():
    june_then_december = [
        *report("2018-08-27", year("2018-06-29"), year("2017-06-30")),
        *report("2019-08-22", year("2019-06-28"), year("2018-06-29")),
        *report("2021-03-01", year("2021-01-01"), year("2020-01-03"), year("2019-06-28", lines=3)),
        *report("2022-02-25", year("2021-12-31"), year("2021-01-01"), year("2020-01-03")),
    ]
    annual = AnnualFacts(june_then_december, years=10, reported_fiscal_years={
        "A-2018-08-27": 2018, "A-2019-08-22": 2019, "A-2021-03-01": 2020, "A-2022-02-25": 2021})
    assert ends(annual) == {2017: "2017-06-30", 2018: "2018-06-29", 2019: "2019-06-28",
                            2020: "2021-01-01", 2021: "2021-12-31"}
    [change] = annual.year_end_changes()
    assert (change.year_before, change.year_after) == (2019, 2020)
    assert annual.year_before(2020) is None


def test_the_newest_report_settles_the_years_of_a_company_that_took_over_the_registrant():
    facts = [*report("2017-08-11", year("2017-05-31"), year("2016-05-31")),
             *report("2019-05-23", year("2019-03-30"), year("2018-03-31"), year("2017-04-01"))]
    assert ends(AnnualFacts(facts, years=3)) == {2017: "2017-04-01", 2018: "2018-03-31", 2019: "2019-03-30"}


def test_a_year_a_note_only_mentions_moves_nothing():
    facts = [*report("2025-02-01", year("2024-12-31"), year("2023-12-31")),
             *report("2026-02-01", year("2025-12-31"), year("2024-12-31"), year("2026-03-31", lines=1))]
    assert fiscal_year_reference(facts).earlier is None


def test_an_eleven_month_transition_is_no_year():
    facts = [*report("2021-04-28", year("2021-01-31"), year("2020-01-31")),
             *report("2023-03-09", year("2022-12-31"), year("2021-12-31", start="2021-02-01"))]
    assert ends(AnnualFacts(facts, years=10, reported_fiscal_years={"A-2021-04-28": 2020, "A-2023-03-09": 2022})) == {
        2019: "2020-01-31", 2020: "2021-01-31", 2022: "2022-12-31"}


def test_two_years_never_share_a_name():
    facts = [*report("2021-08-01", year("2021-06-30"), year("2020-06-30")),
             *report("2023-02-01", year("2022-12-31"))]
    annual = AnnualFacts(facts, years=10, reported_fiscal_years={"A-2021-08-01": 2022, "A-2023-02-01": 2022})
    assert ends(annual) == {2020: "2020-06-30", 2021: "2021-06-30", 2022: "2022-12-31"}


def test_a_transition_report_names_no_year():
    facts = [*MOVED_TO_MARCH, *report("2022-05-09", year("2021-12-31"), form="10-KT"),
             *report("2022-05-10", year("2021-12-31"), form="10-KT")]
    named = {"A-2021-02-24": 2020, "A-2022-02-23": 2021, "A-2022-05-09": 2022, "A-2022-05-10": 2022}
    assert 2021 in ends(AnnualFacts(facts, years=10, reported_fiscal_years=named))


@pytest.mark.parametrize(("ended", "before"), [
    (date(2021, 6, 30), (2021, 2)), (None, (2022, 1)), (date(2021, 9, 30), None)])
def test_the_period_a_year_before_is_found_by_its_date(ended, before):
    known = {(2021, 2): ended} if ended else {(2022, 1): None}
    assert a_year_before((2023, 1), {**known, (2023, 1): date(2022, 6, 30)}) == before


def dated_quarters(*ends: str) -> dict[tuple[int, int], date]:
    names = [(2016, 1), (2016, 2), (2016, 3), (2016, 4), (2017, 1)]
    return {name: date.fromisoformat(end) for name, end in zip(names, ends)}


def test_quarters_that_follow_on_are_compared_though_their_ends_drift():
    ends = dated_quarters("2016-03-19", "2016-06-11", "2016-09-03", "2016-12-31", "2017-03-31")
    assert a_year_before((2017, 1), ends) == (2016, 1)


@pytest.mark.parametrize("ends", [
    pytest.param(("2015-08-31", "2015-11-30", "2016-02-29", "2016-05-31", "2016-09-30"), id="a month missing"),
    pytest.param(("2015-10-31", "2016-01-31", "2016-04-30", "2016-07-31", "2016-09-30"), id="a month counted twice"),
])
def test_quarters_that_do_not_follow_on_are_not_compared(ends):
    ends = dated_quarters(*ends)
    assert a_year_before((2017, 1), ends) is None


def test_a_period_without_a_date_is_read_by_its_name():
    assert a_year_before((2027, None), {(2027, None): None}) == (2026, None)


def test_a_twelve_month_column_of_a_transition_report_never_replaces_a_reported_year():
    facts = [
        *report("2021-02-24", year("2020-12-31"), year("2019-12-31")),
        *report("2022-02-23", year("2021-12-31"), year("2020-12-31")),
        *report("2022-05-20", year("2022-03-31"), year("2021-12-31"), form="10-KT"),
        *report("2023-05-24", year("2023-03-31", start="2022-04-01"), year("2022-03-31"), year("2021-12-31")),
    ]

    assert ends(AnnualFacts(facts, years=10)) == {
        2019: "2019-12-31", 2020: "2020-12-31", 2021: "2021-12-31", 2023: "2023-03-31"}


def test_a_transition_report_has_no_vote_on_the_names_of_the_years():
    facts = [
        *report("2021-02-24", year("2020-12-31"), year("2019-12-31")),
        *report("2022-05-20", year("2021-12-31"), year("2020-12-31"), form="10-KT"),
        *report("2022-06-20", year("2021-12-31"), form="10-KT"),
    ]

    annual = AnnualFacts(facts, years=10, reported_fiscal_years={
        "A-2021-02-24": 2020, "A-2022-05-20": 2022, "A-2022-06-20": 2022})

    assert ends(annual) == {2019: "2019-12-31", 2020: "2020-12-31", 2021: "2021-12-31"}

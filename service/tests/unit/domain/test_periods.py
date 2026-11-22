from datetime import date

from research_data.domain import periods
from research_data.domain.records import Period


def test_annual_spans():
    assert periods.is_annual(Period(date(2025, 6, 1), date(2026, 5, 31)))
    assert not periods.is_annual(Period(None, date(2026, 5, 31)))


def test_a_year_range_without_another_leaves_the_years_on_both_sides():
    assert periods.YearRange(None, None).without(periods.YearRange(2020, 2022)) == [
        periods.YearRange(None, 2019), periods.YearRange(2023, None)]

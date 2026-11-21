from datetime import date, timedelta

from research_data.domain import periods
from research_data.domain.records import Period


def test_annual_spans():
    assert periods.is_annual(Period(date(2025, 6, 1), date(2026, 5, 31)))
    assert not periods.is_annual(Period(None, date(2026, 5, 31)))


def test_a_fiscal_year_spans_340_to_400_days():
    start = date(2025, 1, 1)
    spans = {days: periods.is_annual(Period(start, start + timedelta(days=days))) for days in (339, 340, 400, 401)}

    assert spans == {339: False, 340: True, 400: True, 401: False}

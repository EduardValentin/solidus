from datetime import date

from research_data.domain import periods
from research_data.domain.records import Period


def test_annual_and_quarter_spans():
    assert periods.is_annual(Period(date(2025, 6, 1), date(2026, 5, 31)))
    assert periods.is_quarter(Period(date(2026, 3, 1), date(2026, 5, 31)))
    assert not periods.is_annual(Period(None, date(2026, 5, 31)))

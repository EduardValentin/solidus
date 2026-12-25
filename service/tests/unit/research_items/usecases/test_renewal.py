from datetime import date

from solidus.kernel.facade import LineItemValue
from solidus.research_items.ports.facade import Stamp
from solidus.research_items.usecases.facade import latest_stamp, needs_renewal

SAVED = Stamp(date(2025, 5, 31), 2025)
NEW_QUARTER = Stamp(date(2025, 8, 31), 2025)
NEW_YEAR = Stamp(date(2026, 5, 31), 2026)


def value(period_type, fiscal_year, period_end, fiscal_quarter=None):
    return LineItemValue("revenue", period_type, fiscal_year, fiscal_quarter, period_end, 1.0, "resolved", None, "")


def test_a_quarter_item_needs_renewal_after_a_later_period_end():
    assert needs_renewal("quarter", SAVED, NEW_QUARTER)
    assert not needs_renewal("quarter", SAVED, SAVED)


def test_an_annual_item_ignores_a_new_quarter():
    assert not needs_renewal("annual_report", SAVED, NEW_QUARTER)
    assert needs_renewal("annual_report", SAVED, NEW_YEAR)


def test_a_never_item_never_needs_renewal():
    assert not needs_renewal("never", SAVED, NEW_YEAR)


def test_the_latest_stamp_is_read_from_the_values():
    values = [value("FY", 2025, date(2025, 5, 31)), value("FY", 2024, date(2024, 5, 31)),
              value("Q", 2026, date(2025, 8, 31), 1)]
    assert latest_stamp(values) == Stamp(date(2025, 8, 31), 2025)


def test_there_is_no_stamp_without_values_or_without_an_annual_report():
    assert latest_stamp([]) is None
    assert latest_stamp([value("Q", 2026, date(2025, 8, 31), 1)]) is None

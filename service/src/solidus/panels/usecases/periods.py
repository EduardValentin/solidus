from collections.abc import Mapping
from datetime import date

from solidus.figures.facade import a_year_before

QUARTER_MAX_DAYS = 130

Period = tuple[int, int | None]
Ends = Mapping[Period, date | None]


def time_order(period: Period) -> tuple[int, int]:
    year, quarter = period
    after_the_fourth_quarter = 5
    return year, quarter or after_the_fourth_quarter


def period_label(period: Period) -> str:
    year, quarter = period
    return f"FY{year}" if quarter is None else f"FY{year} Q{quarter}"


def quarter_before(period: Period, ends: Ends) -> Period | None:
    year, quarter = period
    if quarter is None:
        return a_year_before(period, ends)
    before = (year - 1, 4) if quarter == 1 else (year, quarter - 1)
    ended, end = ends.get(before), ends.get(period)
    return None if ended and end and (end - ended).days > QUARTER_MAX_DAYS else before

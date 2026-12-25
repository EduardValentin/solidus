Period = tuple[int, int | None]


def year_before(period: Period) -> Period:
    year, quarter = period
    return year - 1, quarter


def time_order(period: Period) -> tuple[int, int]:
    year, quarter = period
    after_the_fourth_quarter = 5
    return year, quarter or after_the_fourth_quarter


def period_label(period: Period) -> str:
    year, quarter = period
    return f"FY{year}" if quarter is None else f"FY{year} Q{quarter}"


def quarter_before(period: Period) -> Period:
    year, quarter = period
    if quarter is None:
        return year - 1, None
    return (year - 1, 4) if quarter == 1 else (year, quarter - 1)

from research_data.domain.records import Period

ANNUAL_SPAN_MIN_DAYS = 340
ANNUAL_SPAN_MAX_DAYS = 400
QUARTER_SPAN_MIN_DAYS = 80
QUARTER_SPAN_MAX_DAYS = 100


def is_annual(period: Period) -> bool:
    return period.days is not None and ANNUAL_SPAN_MIN_DAYS <= period.days <= ANNUAL_SPAN_MAX_DAYS


def is_quarter(period: Period) -> bool:
    return period.days is not None and QUARTER_SPAN_MIN_DAYS <= period.days <= QUARTER_SPAN_MAX_DAYS

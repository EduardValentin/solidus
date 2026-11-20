from research_data.domain.records import Period

ANNUAL_SPAN_MIN_DAYS = 340
ANNUAL_SPAN_MAX_DAYS = 400


def is_annual(period: Period) -> bool:
    return period.days is not None and ANNUAL_SPAN_MIN_DAYS <= period.days <= ANNUAL_SPAN_MAX_DAYS


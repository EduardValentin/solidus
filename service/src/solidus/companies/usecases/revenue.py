from collections.abc import Sequence

from solidus.kernel.facade import LineItemValue, MetricValue

SHOWN_YEARS = 5


def recent_revenue(values: Sequence[LineItemValue], metrics: Sequence[MetricValue]) -> dict | None:
    stored = {each.fiscal_year: each.value for each in values
              if each.line_item == "revenue" and each.period_type == "FY"}
    with_amount = [year for year, value in stored.items() if value is not None]
    if not with_amount:
        return None
    latest = max(each.fiscal_year for each in values if each.period_type == "FY")
    known = max(with_amount)
    first = max(min(stored), latest - SHOWN_YEARS + 1)
    growth = next((each.value for each in metrics
                   if (each.metric, each.period_type, each.fiscal_year) == ("revenue_growth_pct", "FY", latest)), None)
    return {
        "years": [{"fiscal_year": year, "value": stored.get(year)} for year in range(first, latest + 1)],
        "last_known": None if known == latest else {"fiscal_year": known, "value": stored[known]},
        "growth_pct": growth,
        "compared_with": None if growth is None else latest - 1,
    }

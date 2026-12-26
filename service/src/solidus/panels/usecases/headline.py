import math
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta

from solidus.figures.facade import yoy_growth
from solidus.kernel.facade import BreakdownFigure, REGISTRY, written_period
from solidus.panels.ports.facade import SeriesSpec
from solidus.panels.usecases.panel_rules import ASSUMPTION_ACTUAL, BAR_LINE
from solidus.panels.usecases.periods import Period, period_label, quarter_before, time_order, year_before
from solidus.reports.tables.facade import figure_text

PERIODS_OF_HISTORY = 5
DAYS_A_52_OR_53_WEEK_YEAR_MAY_RUN_OVER = timedelta(days=7)
BALANCE_SHEET_METRICS = frozenset({"total_debt", "net_debt", "invested_capital", "book_value_per_diluted_share"})


def leads(panel_type: str, spec: SeriesSpec) -> bool:
    if panel_type == BAR_LINE:
        return spec.axis == "bar"
    if panel_type == ASSUMPTION_ACTUAL:
        return spec.role == "actual"
    return True


def compared_with(spec: SeriesSpec) -> Callable[[Period], Period]:
    """A flow is read against the same period a year earlier, so a season is read against itself; an amount
    on the balance sheet against the end of the period before."""
    figure = spec.figure
    on_balance_sheet = figure is not None and spec.transform is None and (
        figure.source == "metric" and figure.name in BALANCE_SHEET_METRICS
        or figure.source == "line_item" and figure.name in REGISTRY and REGISTRY[figure.name].statement == "balance")
    return quarter_before if on_balance_sheet else year_before


def headline_of(label: str, unit: str | None, values: Mapping[Period, float | None],
                headings: Mapping[Period, str] | None = None, company_latest: Period | None = None,
                earlier: Callable[[Period], Period] = year_before) -> dict | None:
    """The figure in the company's latest period, never an older one; without a value there, the last one known."""
    if not values:
        return None
    periods = set(values) | ({company_latest} if company_latest else set())
    periods = sorted(periods, key=time_order)
    latest = periods[-1]
    value = values.get(latest)
    previous = None if value is None else values.get(earlier(latest))

    def named(period: Period) -> str:
        return period_label(period) if headings is None or period not in headings else headings[period]

    known = next((period for period in reversed(periods) if values.get(period) is not None), None)
    return {
        "label": label,
        "unit": unit,
        "period": named(latest),
        "value": value,
        "last_known": None if value is not None or known is None
        else {"period": named(known), "value": values[known]},
        "previous_period": None if previous is None else named(earlier(latest)),
        "previous": previous,
        "change_pct": None if unit == "percent" or value is None else _change_pct(value, previous),
        "history": [values.get(period) for period in periods[-PERIODS_OF_HISTORY:]],
    }


def _change_pct(value: float, previous: float | None) -> float | None:
    """No percentage across zero: it would say nothing about the size of the change."""
    if value <= 0:
        return None
    [change] = yoy_growth([value], [previous])
    return change if change is not None and math.isfinite(change) else None


def breakdown_summary(figures: Sequence[BreakdownFigure], company_latest: Period | None) -> dict:
    years = [figure.fiscal_year for figure in figures if figure.value is not None]
    if not years:
        return {"headline": None, "members": None}
    latest = sorted((figure for figure in figures if figure.fiscal_year == max(years)), key=lambda each: each.position)
    largest = max((figure for figure in latest if figure.value is not None), key=lambda each: each.value).member
    shares = {(figure.fiscal_year, None): figure.share_pct for figure in figures if figure.member == largest}
    headline = headline_of(largest, "percent", shares, company_latest=company_latest)
    of_year = "" if headline["value"] is None else f" in {headline['period']}"
    return {
        "headline": headline | {"label": f"{largest}, share of revenue{of_year}"},
        "members": [{"label": figure.member, "text": figure_text(figure.value, "USD"), "growth_pct": figure.growth_pct,
                     "share_pct": figure.share_pct, "compared_with": None if figure.growth_pct is None else period_label((max(years) - 1, None))}
                    for figure in latest],
    }


def table_headline(table: Mapping, company_latest: Period | None) -> dict | None:
    headings = [heading.partition(", ended ")[0] for heading in table["columns"][1:]]
    periods = [_period_of(heading) for heading in headings]
    if None in periods or len(set(periods)) < len(periods):
        return None
    if not all(written_period(heading) and period[1] is None for heading, period in zip(headings, periods)):
        company_latest = None
    for row in table["rows"]:
        name, *cells = row["cells"]
        unit = next((cell["unit"] for cell in cells if cell["value"] is not None), None)
        if unit is not None:
            values = {period: cell["value"] for period, cell in zip(periods, cells, strict=True)}
            return headline_of(name["text"].strip(), unit, values, dict(zip(periods, headings)), company_latest)
    return None


def _period_of(heading: str) -> Period | None:
    if written := written_period(heading):
        return written.fiscal_year, written.fiscal_quarter
    try:
        end = datetime.strptime(heading.removeprefix("Year ended "), "%d %b %Y")
    except ValueError:
        return None
    return (end - DAYS_A_52_OR_53_WEEK_YEAR_MAY_RUN_OVER).year, None

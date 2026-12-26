from collections.abc import Mapping, Sequence
from datetime import date

from solidus.figures.fiscal_years import a_year_before, years_between
from solidus.kernel.facade import LineItemValue, MetricValue

GROWTH_FIGURES = ("revenue", "operating_income", "net_income", "eps", "fcf")
COMPOUND_YEARS = (3, 5)
QUARTERS_IN_YEAR = 4
FOUR_QUARTERS_MAX_DAYS_BETWEEN_ENDS = 300

Period = tuple[str, int, int | None]
Series = Mapping[Period, float]
Ends = Mapping[tuple[int, int | None], date]


def _positive(value: float | None) -> bool:
    return value is not None and value > 0


def _growth_pct(later: float | None, earlier: float | None) -> float | None:
    if later is None or not _positive(earlier):
        return None
    return (later - earlier) / earlier * 100.0


def _compound_pct(later: float | None, earlier: float | None, years: int) -> float | None:
    if years <= 0 or not _positive(later) or not _positive(earlier):
        return None
    return ((later / earlier) ** (1 / years) - 1) * 100.0


def _series(figure: str, values: Sequence[LineItemValue], metrics: Sequence[MetricValue]) -> dict[Period, float | None]:
    if figure in ("eps", "fcf"):
        return {(m.period_type, m.fiscal_year, m.fiscal_quarter): m.value for m in metrics if m.metric == figure}
    return {(v.period_type, v.fiscal_year, v.fiscal_quarter): v.value for v in values if v.line_item == figure}


def _ends_by_type(values: Sequence[LineItemValue]) -> dict[str, dict[tuple[int, int | None], date]]:
    ends: dict[str, dict[tuple[int, int | None], date]] = {}
    for value in values:
        ends.setdefault(value.period_type, {})[value.fiscal_year, value.fiscal_quarter] = value.period_end
    return ends


def _trailing_year_before(series: Series, end: date, quarter_ends: Ends) -> float | None:
    ending = sorted(quarter_ends, key=quarter_ends.__getitem__)
    last = next((place for place, quarter in enumerate(ending) if years_between(quarter_ends[quarter], end) == 1), -1)
    window = ending[max(last + 1 - QUARTERS_IN_YEAR, 0):last + 1]
    if len(window) < QUARTERS_IN_YEAR or \
            (quarter_ends[window[-1]] - quarter_ends[window[0]]).days > FOUR_QUARTERS_MAX_DAYS_BETWEEN_ENDS:
        return None
    quarters = [series.get(("Q", *quarter)) for quarter in window]
    return None if any(q is None for q in quarters) else sum(quarters)


def _prior_year_growth(series: Series, period: Period, ends: Mapping[str, Ends]) -> float | None:
    period_type, *dated = period
    of_type = ends.get(period_type, {})
    before = a_year_before(tuple(dated), of_type)
    earlier = None if before is None else series.get((period_type, *before))
    if earlier is None and period_type == "TTM" and tuple(dated) in of_type:
        earlier = _trailing_year_before(series, of_type[tuple(dated)], ends.get("Q", {}))
    return _growth_pct(series.get(period), earlier)


def _compound_growth(series: Series, first_year: int, latest_year: int, years: int, ends: Ends) -> float | None:
    """Nothing when the year end moved in between, because the two years are not `years` times twelve months apart."""
    first, latest = ends.get((first_year, None)), ends.get((latest_year, None))
    if first is None or latest is None or years_between(first, latest) != years:
        return None
    return _compound_pct(series.get(("FY", latest_year, None)), series.get(("FY", first_year, None)), years)


def growth_metrics(values: Sequence[LineItemValue], metrics: Sequence[MetricValue]) -> list[MetricValue]:
    periods = sorted({*((v.period_type, v.fiscal_year, v.fiscal_quarter) for v in values),
                      *((m.period_type, m.fiscal_year, m.fiscal_quarter) for m in metrics)},
                     key=lambda p: (p[0], p[1], p[2] or 0))
    fiscal_years = [year for period_type, year, _ in periods if period_type == "FY"]
    first_year, latest_year = (min(fiscal_years), max(fiscal_years)) if fiscal_years else (0, 0)

    ends = _ends_by_type(values)
    annual_ends = ends.get("FY", {})

    rows = []
    for figure in GROWTH_FIGURES:
        series = _series(figure, values, metrics)
        for period in periods:
            period_type, fiscal_year, fiscal_quarter = period

            def row(name: str, value: float | None) -> None:
                rows.append(MetricValue(f"{figure}_{name}", period_type, fiscal_year, fiscal_quarter, value, (figure,)))

            row("growth_pct", _prior_year_growth(series, period, ends))
            if period_type != "FY":
                continue
            for years in COMPOUND_YEARS:
                row(f"growth_{years}y_pct",
                    _compound_growth(series, fiscal_year - years, fiscal_year, years, annual_ends))
            if fiscal_year == latest_year:
                row("growth_window_pct",
                    _compound_growth(series, first_year, latest_year, latest_year - first_year, annual_ends))
    return rows

from collections.abc import Mapping, Sequence

from research_data.domain.records import LineItemValue, MetricValue

GROWTH_FIGURES = ("revenue", "operating_income", "net_income", "eps", "fcf")
COMPOUND_YEARS = (3, 5)
QUARTERS_IN_YEAR = 4

Period = tuple[str, int, int | None]
Series = Mapping[Period, float]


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


def _quarter_back(fiscal_year: int, fiscal_quarter: int, steps: int) -> tuple[int, int]:
    index = fiscal_year * QUARTERS_IN_YEAR + fiscal_quarter - 1 - steps
    return index // QUARTERS_IN_YEAR, index % QUARTERS_IN_YEAR + 1


def _trailing_year_before(series: Series, fiscal_year: int, fiscal_quarter: int) -> float | None:
    stored = series.get(("TTM", fiscal_year - 1, fiscal_quarter))
    if stored is not None:
        return stored
    quarters = [series.get(("Q", *_quarter_back(fiscal_year, fiscal_quarter, steps)))
                for steps in range(QUARTERS_IN_YEAR, 2 * QUARTERS_IN_YEAR)]
    return None if any(q is None for q in quarters) else sum(quarters)


def _prior_year_growth(series: Series, period: Period) -> float | None:
    period_type, fiscal_year, fiscal_quarter = period
    later = series.get(period)
    if period_type == "FY":
        earlier = series.get(("FY", fiscal_year - 1, None))
    elif period_type == "Q":
        earlier = series.get(("Q", fiscal_year - 1, fiscal_quarter))
    else:
        earlier = _trailing_year_before(series, fiscal_year, fiscal_quarter)
    return _growth_pct(later, earlier)


def growth_metrics(values: Sequence[LineItemValue], metrics: Sequence[MetricValue]) -> list[MetricValue]:
    periods = sorted({*((v.period_type, v.fiscal_year, v.fiscal_quarter) for v in values),
                      *((m.period_type, m.fiscal_year, m.fiscal_quarter) for m in metrics)},
                     key=lambda p: (p[0], p[1], p[2] or 0))
    fiscal_years = [year for period_type, year, _ in periods if period_type == "FY"]
    first_year, latest_year = (min(fiscal_years), max(fiscal_years)) if fiscal_years else (0, 0)

    rows = []
    for figure in GROWTH_FIGURES:
        series = _series(figure, values, metrics)
        for period in periods:
            period_type, fiscal_year, fiscal_quarter = period

            def row(name: str, value: float | None) -> None:
                rows.append(MetricValue(f"{figure}_{name}", period_type, fiscal_year, fiscal_quarter, value, (figure,)))

            row("growth_pct", _prior_year_growth(series, period))
            if period_type != "FY":
                continue
            later = series.get(period)
            for years in COMPOUND_YEARS:
                row(f"growth_{years}y_pct", _compound_pct(later, series.get(("FY", fiscal_year - years, None)), years))
            if fiscal_year == latest_year:
                row("growth_window_pct",
                    _compound_pct(later, series.get(("FY", first_year, None)), latest_year - first_year))
    return rows

from collections.abc import Iterable, Sequence

from solidus.figures.facade import tracking_status
from solidus.kernel.facade import Better, FigurePoint, FigureSeries
from solidus.projections.usecases.base_year import projected_years

QUARTERS_IN_PROGRESS = (1, 2, 3)


def judged_periods(assumed: Sequence[float], base_fiscal_year: int, annual: FigureSeries | None,
                   trailing: FigureSeries | None, unit: str, better: Better) -> dict:
    years = projected_years(base_fiscal_year)

    def entry(point: FigurePoint) -> dict:
        place = point.fiscal_year - years.start
        value = assumed[place] if place < len(assumed) else None
        return {"assumed": value, "reported": point.value,
                "status": tracking_status(value, point.value, unit, better)}

    reported = [point for point in _reported(annual) if point.fiscal_year in years]
    latest = max(reported, key=lambda point: point.fiscal_year, default=None)
    completed_year = base_fiscal_year if latest is None else latest.fiscal_year
    running = max(
        (point for point in _reported(trailing)
         if point.fiscal_quarter in QUARTERS_IN_PROGRESS
         and point.fiscal_year in years and point.fiscal_year > completed_year),
        key=lambda point: (point.fiscal_year, point.fiscal_quarter), default=None)

    completed = None if latest is None else {"fiscal_year": latest.fiscal_year, **entry(latest)}
    in_progress = None if running is None else {
        "fiscal_year": running.fiscal_year, "fiscal_quarter": running.fiscal_quarter,
        **entry(running), "in_progress": True}
    counted = completed or in_progress
    return {
        "status": "no_data" if counted is None else counted["status"],
        "reason": f"nothing was reported after FY{base_fiscal_year}" if counted is None else "",
        "completed": completed,
        "in_progress": in_progress,
    }


def _reported(series: FigureSeries | None) -> Iterable[FigurePoint]:
    return [] if series is None else [point for point in series.points if point.value is not None]

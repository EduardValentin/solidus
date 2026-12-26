from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace

from solidus.figures.facade import TOLERANCE_PCT, TOLERANCE_POINTS, tracking_status, TRACKING_STATUSES, years_between
from solidus.kernel.facade import (
    Better,
    FigureAddress,
    FigurePoint,
    FigureSeries,
    PROJECTION_CASES,
    ProjectionNode,
    StoredProjection,
)
from solidus.projections.usecases.base_year import names_reported_figure, projected_years
from solidus.projections.usecases.reading import address_answer

QUARTERS_IN_PROGRESS = (1, 2, 3)
RULE = (
    "Each assumption is compared with what the company reported for the latest completed fiscal year "
    f"since {{since}}. It is on track when the reported value is within {TOLERANCE_PCT:g}% of the assumed "
    f"value, or within {TOLERANCE_POINTS:.1f} point for a percentage; ahead when it is better by more; "
    "behind when it is worse by more; no data when nothing was reported. A year in progress is judged on "
    "its trailing twelve months and is labelled as in progress."
)


def projection_tracking(projection: StoredProjection,
                        series: Callable[[FigureAddress], FigureSeries | None]) -> dict:
    tree = projection.tree
    tracked = [node for node in tree.nodes if node.formula is None and names_reported_figure(node)]
    addresses = dict.fromkeys(address for node in tracked for address in _addresses_of(node))
    read = {address: series(address) for address in addresses}
    return {
        "company": tree.company,
        "base_fiscal_year": tree.base_fiscal_year,
        "rule": RULE.format(since=f"FY{tree.base_fiscal_year}"),
        "tolerance": {"relative_pct": TOLERANCE_PCT, "points_for_percent": TOLERANCE_POINTS},
        "cases": [_case_tracking(projection, case, tracked, read)
                  for case in PROJECTION_CASES if case in projection.results],
    }


def judged_periods(assumed: Sequence[float], base_fiscal_year: int, annual: FigureSeries | None,
                   trailing: FigureSeries | None, unit: str, better: Better) -> dict:
    years = projected_years(base_fiscal_year)

    def entry(point: FigurePoint) -> dict:
        place = point.fiscal_year - years.start
        value = assumed[place] if place < len(assumed) else None
        return {"assumed": value, "reported": point.value,
                "status": tracking_status(value, point.value, unit, better)}

    base_end = next((point.period_end for point in _points(annual) if point.fiscal_year == base_fiscal_year), None)

    def ends_with_its_projected_year(point: FigurePoint) -> bool:
        return base_end is None or point.period_end is None or \
            years_between(base_end, point.period_end) == point.fiscal_year - base_fiscal_year

    since = [point for point in _reported(annual) if point.fiscal_year in years]
    reported = [point for point in since if ends_with_its_projected_year(point)]
    year_end_moved = len(reported) < len(since)
    latest = max(reported, key=lambda point: point.fiscal_year, default=None)
    completed_year = base_fiscal_year if latest is None else latest.fiscal_year
    running = max(
        (point for point in _reported(trailing)
         if not year_end_moved and point.fiscal_quarter in QUARTERS_IN_PROGRESS
         and point.fiscal_year in years and point.fiscal_year > completed_year),
        key=lambda point: (point.fiscal_year, point.fiscal_quarter), default=None)

    completed = None if latest is None else {"fiscal_year": latest.fiscal_year, **entry(latest)}
    in_progress = None if running is None else {
        "fiscal_year": running.fiscal_year, "fiscal_quarter": running.fiscal_quarter,
        **entry(running), "in_progress": True}
    counted = completed or in_progress
    return {
        "status": "no_data" if counted is None else counted["status"],
        "reason": "" if counted is not None else
        f"the fiscal year end moved after FY{base_fiscal_year}, so no reported year matches a projected one"
        if year_end_moved else f"nothing was reported after FY{base_fiscal_year}",
        "completed": completed,
        "in_progress": in_progress,
    }


def _addresses_of(node: ProjectionNode) -> tuple[FigureAddress, FigureAddress, FigureAddress]:
    return node.reported, replace(node.reported, period_type="FY"), replace(node.reported, period_type="TTM")


def _case_tracking(projection: StoredProjection, case: str, tracked: Sequence[ProjectionNode],
                   read: Mapping[FigureAddress, FigureSeries | None]) -> dict:
    values = projection.values[case].values
    assumptions = [_assumption(node, values.get(node.name, ()), projection.tree.base_fiscal_year, read)
                   for node in tracked]
    counts = Counter(each["status"] for each in assumptions)
    return {"case": case, "counts": {status: counts[status] for status in TRACKING_STATUSES},
            "assumptions": assumptions}


def _assumption(node: ProjectionNode, assumed: Sequence[float], base_fiscal_year: int,
                read: Mapping[FigureAddress, FigureSeries | None]) -> dict:
    named, annual, trailing = _addresses_of(node)
    if read[named] is None:
        judged = {
            "status": "no_data",
            "reason": f"the figure {named.source}/{named.name} {named.period_type} is no longer stored",
            "completed": None, "in_progress": None}
    else:
        judged = judged_periods(assumed, base_fiscal_year, read[annual], read[trailing], node.unit, node.better)
    return {"node": node.name, "label": node.label, "unit": node.unit, "better": node.better,
            "reported": address_answer(named), **judged}


def _points(series: FigureSeries | None) -> Sequence[FigurePoint]:
    return () if series is None else series.points


def _reported(series: FigureSeries | None) -> Iterable[FigurePoint]:
    return [point for point in _points(series) if point.value is not None]

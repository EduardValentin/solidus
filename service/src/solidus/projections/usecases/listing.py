from collections.abc import Callable, Mapping, Sequence

from solidus.kernel.facade import FigureAddress, FigureSeries, PROJECTION_CASES, StoredProjection
from solidus.projections.usecases.reading import moment, state
from solidus.projections.usecases.tracking import projection_tracking, RULE

SINCE_THE_BASE_YEAR = "the projection's base year"


def projection_list(projections: Sequence[StoredProjection], names: Mapping[str, str],
                    series: Callable[[FigureAddress], FigureSeries | None], *, query: str | None, case: str,
                    status: str | None, min_return_pct: float | None, limit: int, offset: int) -> dict:
    wanted = (query or "").casefold()
    matched = [
        each for each in projections
        if (wanted in each.tree.company.casefold() or wanted in _name(names, each).casefold())
        and (min_return_pct is None or _returns_at_least(each, case, min_return_pct))
    ]
    counted: dict[str, dict] = {}

    def counts_of(projection: StoredProjection) -> dict:
        company = projection.tree.company
        if company not in counted:
            tracking = projection_tracking(projection, series)
            counted[company] = {each["case"]: each["counts"] for each in tracking["cases"]}
        return counted[company]

    if status is not None:
        matched = [each for each in matched if counts_of(each).get(case, {}).get(status, 0) > 0]
    page = matched[offset:offset + limit]
    return {
        "rule": RULE.format(since=SINCE_THE_BASE_YEAR),
        "projections": [_row(each, _name(names, each), counts_of(each)) for each in page],
        "total": len(matched),
        "more": max(len(matched) - offset - len(page), 0),
    }


def _name(names: Mapping[str, str], projection: StoredProjection) -> str:
    return names.get(projection.tree.company, projection.tree.company)


def _returns_at_least(projection: StoredProjection, case: str, least: float) -> bool:
    result = projection.results.get(case)
    return result is not None and result.yearly_return_pct is not None and result.yearly_return_pct >= least


def _row(projection: StoredProjection, name: str, counts: Mapping[str, dict]) -> dict:
    return {
        "company": projection.tree.company,
        "name": name,
        "base_fiscal_year": projection.tree.base_fiscal_year,
        "state": state(projection),
        "settled_at": moment(projection.settled_at),
        "cases": [{"case": case, "yearly_return_pct": projection.results[case].yearly_return_pct,
                   "share_price": projection.results[case].share_price, "counts": counts[case]}
                  for case in PROJECTION_CASES if case in projection.results],
    }

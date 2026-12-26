from collections.abc import Mapping, Sequence
from datetime import datetime

from solidus.figures.facade import project_tree, tree_problems
from solidus.kernel.facade import (
    CaseValues,
    PROJECTION_CASES,
    ProjectionNode,
    ProjectionRefused,
    ProjectionTree,
    StoredProjection,
    TreeProjection,
)
from solidus.projections.ports.facade import NoProjection, ReportedFigures
from solidus.projections.usecases.base_year import (
    base_values,
    choose_base_year,
    missing_figure_problems,
    price_problems,
    projected_years,
    ReportedCompany,
    SeriesByAddress,
    split_problems,
    tracked_series,
)
from solidus.projections.usecases.given import ValuesByYear

NO_BASE_YEAR = 0


def refuse_any(problems: Sequence[str]) -> None:
    if problems:
        raise ProjectionRefused(list(dict.fromkeys(problems)))


def required_projection(company: str, held: StoredProjection | None) -> StoredProjection:
    if held is None:
        raise NoProjection(f"{company} has no projection")
    return held


def settle_problems(held: StoredProjection) -> list[str]:
    missing = [
        f"the {case} case has no values, so the projection cannot be settled; set them with set_projection_values"
        for case in PROJECTION_CASES if case not in held.values
    ]
    if held.lens is None:
        missing.append("the projection has no lens, so it cannot be settled; set one with set_projection_reasoning")
    return missing + [
        f"{name} has no basis, so the projection cannot be settled; write one with set_projection_reasoning"
        for name in assumptions_of(held.tree) if name not in held.basis
    ]


def saved_tree(held: StoredProjection | None, nodes: tuple[ProjectionNode, ...], base_fiscal_year: int | None,
               given: Mapping[str, ValuesByYear], company: ReportedCompany, figures: ReportedFigures,
               at: datetime) -> StoredProjection:
    stored_year = None if held is None else held.tree.base_fiscal_year
    base_year, base_year_problems = choose_base_year(company, base_fiscal_year, stored_year)
    tree = ProjectionTree(company.ticker, NO_BASE_YEAR if base_year is None else base_year, nodes)
    series = tracked_series(figures, nodes)
    refuse_any([
        *tree_problems(tree),
        *price_problems(company),
        *base_year_problems,
        *split_problems(company, tree.base_fiscal_year),
        *_lost_years_problems(held, tree, given),
        *([] if base_year is None else _year_problems(tree, given)),
        *missing_figure_problems(company, nodes, series),
    ])
    return _recalculated(held, tree, given, company, series, at)


def with_case_values(held: StoredProjection, case: str, given: ValuesByYear, company: ReportedCompany,
                     figures: ReportedFigures, at: datetime) -> StoredProjection:
    tree = held.tree
    refuse_any([
        *price_problems(company),
        *split_problems(company, tree.base_fiscal_year),
        *_year_problems(tree, {case: given}),
    ])
    return _recalculated(held, tree, {case: given}, company, tracked_series(figures, tree.nodes), at)


def assumptions_of(tree: ProjectionTree) -> list[str]:
    return list(dict.fromkeys(node.name for node in tree.nodes if node.formula is None))


def _lost_years_problems(held: StoredProjection | None, tree: ProjectionTree,
                         given: Mapping[str, ValuesByYear]) -> list[str]:
    reasons = [] if held is None else _reasons_values_no_longer_fit(held.tree, tree)
    if not reasons:
        return []
    return [
        f"the {case} case would lose its years: give the five values of every assumption for it in values "
        f"({', '.join(reasons)})"
        for case in PROJECTION_CASES if case in held.values and not _is_complete(tree, given.get(case, {}))
    ]


def _reasons_values_no_longer_fit(before: ProjectionTree, after: ProjectionTree) -> list[str]:
    old, new = assumptions_of(before), assumptions_of(after)
    reasons = []
    if before.base_fiscal_year != after.base_fiscal_year:
        reasons.append(f"the base year changes from FY{before.base_fiscal_year} to FY{after.base_fiscal_year}")
    reasons += [f"{name} is a new assumption" for name in new if name not in old]
    return reasons + [f"{name} is no longer an assumption" for name in old if name not in new]


def _is_complete(tree: ProjectionTree, given: ValuesByYear) -> bool:
    return all(_has_every_year(tree, given.get(name, {})) for name in assumptions_of(tree))


def _has_every_year(tree: ProjectionTree, by_year: Mapping[int, float]) -> bool:
    return all(year in by_year for year in projected_years(tree.base_fiscal_year))


def _year_problems(tree: ProjectionTree, given: Mapping[str, ValuesByYear]) -> list[str]:
    years = projected_years(tree.base_fiscal_year)
    named = {year for values in given.values() for by_year in values.values() for year in by_year}
    return [f"FY{year} is not a projected year; use FY{years[0]} to FY{years[-1]}"
            for year in sorted(named) if year not in years]


def _recalculated(held: StoredProjection | None, tree: ProjectionTree, given: Mapping[str, ValuesByYear],
                  company: ReportedCompany, series: SeriesByAddress, at: datetime) -> StoredProjection:
    valued = [case for case in PROJECTION_CASES if case in given or (held is not None and case in held.values)]
    values = {case: _merged(held, tree, case, given.get(case, {})) for case in valued}
    base_year = base_values(tree.nodes, series, tree.base_fiscal_year)
    return StoredProjection(
        tree=tree,
        values=values,
        base_year=base_year,
        results=_calculated(tree, values, base_year, company.price.close),
        price=company.price.close,
        price_as_of=company.price.as_of,
        changed_at=at,
        settled_at=None if held is None else held.settled_at,
        lens=None if held is None else held.lens,
        rationale=None if held is None else held.rationale,
        basis=_kept_basis(held, tree),
    )


def _kept_basis(held: StoredProjection | None, tree: ProjectionTree) -> dict[str, str]:
    if held is None:
        return {}
    assumptions = assumptions_of(tree)
    return {name: text for name, text in held.basis.items() if name in assumptions}


def _merged(held: StoredProjection | None, tree: ProjectionTree, case: str, given: ValuesByYear) -> CaseValues:
    assumptions = assumptions_of(tree)
    merged = {name: by_year for name, by_year in _held_by_year(held, case).items() if name in assumptions}
    for name, by_year in given.items():
        merged[name] = {**merged.get(name, {}), **by_year}
    years = projected_years(tree.base_fiscal_year)
    return CaseValues(case, {
        name: tuple(by_year[year] for year in years if year in by_year)
        for name, by_year in merged.items()
        if name not in assumptions or _has_every_year(tree, by_year)
    })


def _held_by_year(held: StoredProjection | None, case: str) -> ValuesByYear:
    if held is None or case not in held.values:
        return {}
    years = projected_years(held.tree.base_fiscal_year)
    return {name: dict(zip(years, values, strict=True)) for name, values in held.values[case].values.items()}


def _calculated(tree: ProjectionTree, values: Mapping[str, CaseValues], base_year: Mapping[str, float],
                price: float) -> dict[str, TreeProjection]:
    results: dict[str, TreeProjection] = {}
    refusals: dict[str, tuple[str, ...]] = {}
    for case, given in values.items():
        try:
            results[case] = project_tree(tree, given, base_year, price)
        except ProjectionRefused as refused:
            refusals[case] = refused.reasons
    refuse_any(_reasons_of_every_case(refusals, len(values)))
    return results


def _reasons_of_every_case(refusals: Mapping[str, tuple[str, ...]], calculated: int) -> list[str]:
    def is_shared(reason: str) -> bool:
        return sum(reason in reasons for reasons in refusals.values()) == calculated

    return [
        reason if is_shared(reason) or f"{case} case" in reason else f"{case} case: {reason}"
        for case, reasons in refusals.items() for reason in reasons
    ]

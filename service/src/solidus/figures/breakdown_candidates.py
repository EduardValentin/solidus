from collections.abc import Sequence

from solidus.figures.breakdowns import AnnualReportSegments, breakdown_figures, reconciliation_failures
from solidus.figures.revenue_structure import BREAKDOWN_AXES, member_groups, nested_products
from solidus.kernel.facade import Breakdown, BreakdownExample, BreakdownMember

MINIMUM_MEMBERS = 2


def _valid_structure(breakdown: Breakdown, report: AnnualReportSegments) -> bool:
    rows = report.current_figures()
    selected = {tuple(sorted(member.tags)) for member in breakdown.members}
    present = selected & {tuple(sorted(tag for _, tag, _ in row.dimensions)) for row in rows}
    groups = member_groups(rows, BREAKDOWN_AXES[breakdown.name])
    if any(present <= group.keys() for group in groups.values()):
        return True
    return breakdown.name == "products" and selected == nested_products(rows, report.total).keys()


def _start_of_run(
    breakdown: Breakdown, reports: Sequence[AnnualReportSegments], fiscal_years: Sequence[int],
) -> int | None:
    failures = reconciliation_failures(breakdown, breakdown_figures(breakdown, reports), reports)
    reported = {report.fiscal_year: report for report in reports}
    start = None
    for year in sorted((year for year in fiscal_years if year <= max(reported)), reverse=True):
        if year in failures or year not in reported or not _valid_structure(breakdown, reported[year]):
            break
        start = year
    return start


def breakdown_candidate(
    name: str, reports: Sequence[AnnualReportSegments], fiscal_years: Sequence[int],
    examples: frozenset[BreakdownExample] = frozenset(),
) -> Breakdown | None:
    """The run of years starts at the earliest of the company's `fiscal_years` from which every one adds up."""
    if not reports:
        return None
    latest = max(reports, key=lambda report: report.fiscal_year)
    groups = member_groups(latest.current_figures(), BREAKDOWN_AXES[name])
    direct = _candidate(name, groups.get((), {}), reports, fiscal_years, latest)
    if direct:
        return direct
    matches = [candidate for fixed, labels in groups.items() if fixed
               if (candidate := _candidate(name, labels, reports, fiscal_years, latest))]
    if matches:
        return matches[0] if len(matches) == 1 else None

    if name == "products":
        nested = nested_products(latest.current_figures(), latest.total)
        if candidate := _candidate(name, nested, reports, fiscal_years, latest):
            return candidate

    # A previous selection can disambiguate overlapping totals on the same axis.
    reused = set()
    for example in examples:
        if example.name != name or not example.reusable:
            continue
        selected = example.members
        for labels in groups.values():
            if selected < labels.keys():
                subset = {tags: labels[tags] for tags in sorted(selected)}
                candidate = _candidate(name, subset, reports, fiscal_years, latest)
                if candidate:
                    reused.add(candidate)
    return next(iter(reused)) if len(reused) == 1 else None


def _candidate(name: str, labels: dict[tuple[str, ...], str], reports: Sequence[AnnualReportSegments],
               fiscal_years: Sequence[int], latest: AnnualReportSegments) -> Breakdown | None:
    if len(labels) < MINIMUM_MEMBERS or "" in labels.values() or len(set(labels.values())) < len(labels):
        return None
    members = tuple(BreakdownMember(label, tags) for tags, label in labels.items())
    every_year = Breakdown(name, "revenue", members, None, None)
    start = _start_of_run(every_year, reports, fiscal_years)
    if start is None:
        return None
    values = {figure.member: figure.value for figure in breakdown_figures(every_year, [latest])}
    if None in values.values():
        return None
    ordered = sorted(members, key=lambda member: (-values[member.name], member.tags))
    return Breakdown(name, "revenue", tuple(ordered), start, None)

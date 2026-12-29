from collections.abc import Mapping, Sequence

from solidus.figures.breakdowns import AnnualReportSegments, breakdown_figures, reconciliation_failures
from solidus.kernel.facade import Breakdown, BreakdownMember, is_annual

BREAKDOWN_AXES: Mapping[str, str] = {
    "segments": "StatementBusinessSegmentsAxis",
    "regions": "StatementGeographicalAxis",
    "products": "ProductOrServiceAxis",
    "channels": "ContractWithCustomerSalesChannelAxis",
}
MINIMUM_MEMBERS = 2


def _groups(report: AnnualReportSegments, axis: str) -> dict[tuple, dict[tuple[str, ...], str]]:
    groups = {}
    for figure in report.figures:
        if (figure.concept not in report.concepts or not is_annual(figure.period)
                or figure.period.end != report.period_end):
            continue
        varying = [d for d in figure.dimensions if d[0].rpartition(":")[2] == axis]
        if len(varying) != 1:
            continue
        fixed = tuple(sorted((a, m) for a, m, _ in figure.dimensions if a != varying[0][0]))
        if any(a.rpartition(":")[2] not in BREAKDOWN_AXES.values() for a, _ in fixed):
            continue
        tags = tuple(sorted(m for _, m, _ in figure.dimensions))
        if len(set(tags)) == len(tags):
            groups.setdefault(fixed, {})[tags] = varying[0][2]
    return groups


def _start_of_run(
    breakdown: Breakdown, reports: Sequence[AnnualReportSegments], fiscal_years: Sequence[int],
) -> int | None:
    failures = reconciliation_failures(breakdown, breakdown_figures(breakdown, reports), reports)
    reported = {report.fiscal_year for report in reports}
    start = None
    for year in sorted((year for year in fiscal_years if year <= max(reported)), reverse=True):
        if year in failures or year not in reported:
            break
        start = year
    return start


def breakdown_candidate(
    name: str, reports: Sequence[AnnualReportSegments], fiscal_years: Sequence[int],
    examples: frozenset[Breakdown] = frozenset(),
) -> Breakdown | None:
    """The run of years starts at the earliest of the company's `fiscal_years` from which every one adds up."""
    if not reports:
        return None
    latest = max(reports, key=lambda report: report.fiscal_year)
    groups = _groups(latest, BREAKDOWN_AXES[name])
    direct = _candidate(name, groups.get((), {}), reports, fiscal_years, latest)
    if direct:
        return direct
    matches = [candidate for fixed, labels in groups.items() if fixed
               if (candidate := _candidate(name, labels, reports, fiscal_years, latest))]
    if matches:
        return matches[0] if len(matches) == 1 else None

    # A previous selection can disambiguate overlapping totals on the same axis.
    reused = set()
    for example in examples:
        if example.name != name or example.line_item != "revenue":
            continue
        selected = {tuple(sorted(member.tags)) for member in example.members}
        if not all(tag.startswith(("us-gaap:", "srt:", "country:")) for tags in selected for tag in tags):
            continue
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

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


def _labels_on_axis(report: AnnualReportSegments, axis: str) -> dict[str, str]:
    labels = {}
    for figure in report.figures:
        if len(figure.dimensions) != 1:
            continue
        [(filed_axis, tag, label)] = figure.dimensions
        if (filed_axis.rpartition(":")[2] == axis and figure.concept in report.concepts
                and is_annual(figure.period) and figure.period.end == report.period_end):
            labels[tag] = label
    return labels


def _start_of_run(breakdown: Breakdown, reports: Sequence[AnnualReportSegments]) -> int | None:
    failures = reconciliation_failures(breakdown, breakdown_figures(breakdown, reports), reports)
    start = None
    for year in sorted((report.fiscal_year for report in reports), reverse=True):
        if year in failures or (start is not None and year != start - 1):
            break
        start = year
    return start


def breakdown_candidate(name: str, reports: Sequence[AnnualReportSegments]) -> Breakdown | None:
    if not reports:
        return None
    latest = max(reports, key=lambda report: report.fiscal_year)
    labels = _labels_on_axis(latest, BREAKDOWN_AXES[name])
    if len(labels) < MINIMUM_MEMBERS or "" in labels.values() or len(set(labels.values())) < len(labels):
        return None
    members = tuple(BreakdownMember(label, (tag,)) for tag, label in labels.items())
    every_year = Breakdown(name, "revenue", members, None, None)
    start = _start_of_run(every_year, reports)
    if start is None:
        return None
    values = {figure.member: figure.value for figure in breakdown_figures(every_year, [latest])}
    ordered = sorted(members, key=lambda member: (-values[member.name], member.tags))
    return Breakdown(name, "revenue", tuple(ordered), start, None)

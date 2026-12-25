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


def breakdown_candidate(name: str, reports: Sequence[AnnualReportSegments]) -> Breakdown | None:
    if not reports:
        return None
    latest = max(reports, key=lambda report: report.fiscal_year)
    labels = _labels_on_axis(latest, BREAKDOWN_AXES[name])
    if len(labels) < MINIMUM_MEMBERS or "" in labels.values() or len(set(labels.values())) < len(labels):
        return None
    candidate = Breakdown(name, "revenue", tuple(BreakdownMember(label, (tag,)) for tag, label in labels.items()),
                          latest.fiscal_year, None)
    figures = breakdown_figures(candidate, [latest])
    if reconciliation_failures(candidate, figures, [latest]):
        return None
    values = {figure.member: figure.value for figure in figures}
    members = sorted(candidate.members, key=lambda member: (-values[member.name], member.tags))
    return Breakdown(name, "revenue", tuple(members), latest.fiscal_year, None)

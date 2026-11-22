from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from research_data.domain.periods import YearRange
from research_data.domain.records import Breakdown, BreakdownFigure, BreakdownMember, SegmentFigure

BREAKDOWN_NAMES = ("segments", "regions", "products", "channels")
BREAKDOWN_LINE_ITEMS = ("revenue",)
BREAKDOWN_TOLERANCE = 0.001
FISCAL_YEAR_MIN_DAYS = 300
FISCAL_YEAR_MAX_DAYS = 400
MEMBER_LABEL_SEPARATOR = " | "


@dataclass(frozen=True)
class AnnualReportSegments:
    fiscal_year: int
    period_end: date
    prior_period_end: date | None
    total: float | None
    concepts: frozenset[str]
    figures: Sequence[SegmentFigure]


def _covered(breakdown: Breakdown, reports: Sequence[AnnualReportSegments]) -> list[AnnualReportSegments]:
    years = YearRange(breakdown.fiscal_year_from, breakdown.fiscal_year_to)
    return [report for report in reports if years.covers(report.fiscal_year)]


def _rows(member: BreakdownMember, report: AnnualReportSegments) -> list[SegmentFigure]:
    tags = set(member.tags)
    return [
        figure for figure in report.figures
        if figure.concept in report.concepts
        and {tag for _, tag, _ in figure.dimensions} == tags
        and figure.period.days is not None
        and FISCAL_YEAR_MIN_DAYS <= figure.period.days <= FISCAL_YEAR_MAX_DAYS
    ]


def _value_ending(rows: Sequence[SegmentFigure], end: date | None) -> float | None:
    if end is None:
        return None
    return next((row.value for row in rows if row.period.end == end), None)


def breakdown_figures(breakdown: Breakdown, reports: Sequence[AnnualReportSegments]) -> list[BreakdownFigure]:
    figures = []
    for report in _covered(breakdown, reports):
        for position, member in enumerate(breakdown.members):
            rows = _rows(member, report)
            value = _value_ending(rows, report.period_end)
            prior = _value_ending(rows, report.prior_period_end)
            share = value / report.total * 100 if value is not None and report.total else None
            growth = (value - prior) / prior * 100 if value is not None and prior is not None and prior > 0 else None
            figures.append(BreakdownFigure(breakdown.name, member.name, position, report.fiscal_year,
                                           report.period_end, value, share, growth))
    return figures


def _millions(amount: float) -> str:
    return f"{amount / 1e6:,.0f}"


def reconciliation_failures(
    breakdown: Breakdown, figures: Sequence[BreakdownFigure], reports: Sequence[AnnualReportSegments],
) -> dict[int, str]:
    failures = {}
    for report in _covered(breakdown, reports):
        year = report.fiscal_year
        values = [f.value for f in figures if f.fiscal_year == year and f.value is not None]
        if not values:
            failures[year] = f"no member of {breakdown.name} has a value in {year}"
        elif report.total is None:
            failures[year] = f"{breakdown.line_item} has no value in {year}"
        elif abs(sum(values) - report.total) > BREAKDOWN_TOLERANCE * abs(report.total):
            failures[year] = (f"members add up to {_millions(sum(values))} against "
                              f"{breakdown.line_item} of {_millions(report.total)} in {year} (millions)")
    return failures


def member_labels(breakdown: Breakdown, reports: Sequence[AnnualReportSegments]) -> dict[str, str]:
    labels = {}
    for member in breakdown.members:
        seen: dict[str, None] = {}
        for report in _covered(breakdown, reports):
            for row in _rows(member, report):
                seen.setdefault(MEMBER_LABEL_SEPARATOR.join(row.member_labels))
        labels[member.name] = MEMBER_LABEL_SEPARATOR.join(seen)
    return labels

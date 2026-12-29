from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from solidus.kernel.facade import (
    Breakdown,
    BreakdownFigure,
    BreakdownMember,
    BREAKDOWN_NAMES,
    CheckResult,
    FiledRow,
    is_annual,
    SegmentFigure,
    YearRange,
)

BREAKDOWN_LINE_ITEMS = ("revenue",)
BREAKDOWN_TOLERANCE = 0.001
MEMBER_LABEL_SEPARATOR = " | "
BREAKDOWN_CHECK_PREFIX = "breakdown:"
MEMBERS_NO_LONGER_ADD_UP = "the members no longer add up to revenue"


@dataclass(frozen=True)
class AnnualReportSegments:
    fiscal_year: int
    period_end: date
    prior_period_end: date | None
    total: float | None
    concepts: frozenset[str]
    figures: Sequence[SegmentFigure]

    def has_filed_total(self, income: Sequence[FiledRow]) -> bool:
        return self.total is not None and any(
            row.concept in self.concepts and row.period.end == self.period_end and is_annual(row.period)
            for row in income)

    def current_figures(self) -> list[SegmentFigure]:
        return [f for f in self.figures if f.concept in self.concepts and is_annual(f.period)
                and f.period.end == self.period_end]


@dataclass(frozen=True)
class AppliedBreakdowns:
    figures: list[BreakdownFigure]
    failures: dict[str, dict[int, str]]
    checks: list[CheckResult]


def _covered(breakdown: Breakdown, reports: Sequence[AnnualReportSegments]) -> list[AnnualReportSegments]:
    years = YearRange(breakdown.fiscal_year_from, breakdown.fiscal_year_to)
    return [report for report in reports if years.covers(report.fiscal_year)]


def _rows(member: BreakdownMember, report: AnnualReportSegments) -> list[SegmentFigure]:
    tags = set(member.tags)
    return [
        figure for figure in report.figures
        if figure.concept in report.concepts
        and len(figure.dimensions) == len(member.tags)
        and {tag for _, tag, _ in figure.dimensions} == tags
        and is_annual(figure.period)
    ]


def _value_ending(rows: Sequence[SegmentFigure], end: date | None) -> float | None:
    if end is None:
        return None
    values = {row.value for row in rows if row.period.end == end}
    return values.pop() if len(values) == 1 else None


def breakdown_figures(breakdown: Breakdown, reports: Sequence[AnnualReportSegments]) -> list[BreakdownFigure]:
    figures = []
    for report in _covered(breakdown, reports):
        for position, member in enumerate(breakdown.members):
            rows = _rows(member, report)
            value = _value_ending(rows, report.period_end)
            prior = _value_ending(rows, report.prior_period_end)
            share = value / report.total * 100 if value is not None and report.total else None
            positive = value is not None and value > 0 and prior is not None and prior > 0
            growth = (value - prior) / prior * 100 if positive else None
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
        if any(len({row.value for row in _rows(member, report) if row.period.end == report.period_end}) > 1
               for member in breakdown.members):
            failures[year] = f"conflicting member amounts for {breakdown.name} in {year}"
        elif not values:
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


def apply_breakdowns(
    breakdowns: Sequence[Breakdown], reports_by_line_item: Mapping[str, Sequence[AnnualReportSegments]],
) -> AppliedBreakdowns:
    figures: list[BreakdownFigure] = []
    failures: dict[str, dict[int, str]] = defaultdict(dict)
    checks: list[CheckResult] = []
    for breakdown in breakdowns:
        reports = _covered(breakdown, reports_by_line_item[breakdown.line_item])
        computed = breakdown_figures(breakdown, reports)
        failed = reconciliation_failures(breakdown, computed, reports)
        if failed:
            failures[breakdown.name].update(failed)
        figures.extend(figure for figure in computed if figure.fiscal_year not in failed)
        checks.extend(
            CheckResult(f"{BREAKDOWN_CHECK_PREFIX}{breakdown.name}", report.fiscal_year,
                        "fail" if report.fiscal_year in failed else "pass", failed.get(report.fiscal_year, ""),
                        MEMBERS_NO_LONGER_ADD_UP if report.fiscal_year in failed else "")
            for report in reports
        )
    return AppliedBreakdowns(figures, dict(failures), checks)

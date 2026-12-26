from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from itertools import pairwise
from types import MappingProxyType

from solidus.kernel.facade import ANNUAL_SPAN_MIN_DAYS, Fact, is_annual

FY_END_TOLERANCE_DAYS = 10
EARLY_JANUARY_LAST_DAY = 10
DAYS_PER_YEAR = 365.25
ANNUAL_REPORT_FORM = "10-K"
TRANSITION_REPORT_FORM = "10-KT"
PRESENTED_SHARE_OF_A_REPORT = 0.25
RECAST_YEAR_MAX_SHIFT_DAYS = 270
QUARTERS_IN_YEAR = 4
SHORTEST_QUARTER_DAYS = 9 * 7
LONGEST_QUARTER_DAYS = 17 * 7
DatedPeriod = tuple[int, int | None]
NO_REPORTED_FISCAL_YEARS: Mapping[str, int] = MappingProxyType({})


@dataclass(frozen=True)
class FiscalYearReference:
    """The fiscal years that share one year end, by the latest of them; `earlier` are those before the end moved."""
    end: date
    label: int
    since: date | None = None
    earlier: "FiscalYearReference | None" = None


@dataclass(frozen=True)
class _AnnualReport:
    end: date
    filed: date


def is_annual_report_duration(fact: Fact) -> bool:
    return fact.form.startswith(ANNUAL_REPORT_FORM) and not fact.period.is_instant and is_annual(fact.period)


def shifted_years(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def years_between(earlier: date, later: date) -> int | None:
    """Nothing when the two days are not a whole number of years apart, give or take a 52 or 53 week year."""
    offset = round((later - earlier).days / DAYS_PER_YEAR)
    if abs((later - shifted_years(earlier, offset)).days) > FY_END_TOLERANCE_DAYS:
        return None
    return offset


def follow_on(ended: date, end: date) -> bool:
    """Whether one quarter lies between the two ends: a month left out or counted twice is outside these lengths."""
    return SHORTEST_QUARTER_DAYS <= (end - ended).days <= LONGEST_QUARTER_DAYS


def _quarters_in_a_row(last: DatedPeriod, count: int, ends: Mapping[DatedPeriod, date | None]) -> list[DatedPeriod] | None:
    """The `count` quarters up to `last`, oldest first; nothing when they do not follow on from each other by date."""
    dated = sorted((quarter for quarter, end in ends.items() if quarter[1] is not None and end is not None),
                   key=ends.__getitem__)
    place = dated.index(last) + 1
    found = dated[max(place - count, 0):place]
    if len(found) < count or not all(follow_on(ends[before], ends[after]) for before, after in pairwise(found)):
        return None
    return found


def a_year_before(period: DatedPeriod, ends: Mapping[DatedPeriod, date | None]) -> DatedPeriod | None:
    """The period that ended a year earlier, by its date; else the fourth quarter before, when the quarters follow on
    from each other. A period with no stored date is read by its name."""
    year, quarter = period
    named = (year - 1, quarter)
    end = ends.get(period)
    if end is None:
        return named
    dated = (other for other, ended in ends.items()
             if ended is not None and (other[1] is None) == (quarter is None) and years_between(ended, end) == 1)
    found = next(dated, None)
    if found is not None:
        return found
    if named in ends and ends[named] is None:
        return named
    in_a_row = None if quarter is None else _quarters_in_a_row(period, QUARTERS_IN_YEAR + 1, ends)
    return None if in_a_row is None else in_a_row[0]


def four_quarters_a_year_before(
    quarter: DatedPeriod, quarter_ends: Mapping[DatedPeriod, date | None],
) -> list[DatedPeriod] | None:
    """The four quarters in a row up to the one a year before `quarter`, oldest first."""
    last = a_year_before(quarter, quarter_ends)
    if last is None or quarter_ends.get(last) is None:
        return None
    return _quarters_in_a_row(last, QUARTERS_IN_YEAR, quarter_ends)


def _presented_ends(ends: Counter[date]) -> list[date]:
    """The years a report presents, without those a note only mentions."""
    most = max(ends.values())
    return [end for end, count in ends.items() if count >= PRESENTED_SHARE_OF_A_REPORT * most]


def _full_year_ends(facts: Sequence[Fact]) -> list[date]:
    """Newest first. The newest report settles which years there are, except that a comparative covering mostly the
    same months as a year with an annual report of its own is that year recast, and is left out."""
    ends_in: dict[str, Counter[date]] = defaultdict(Counter)
    filed: dict[str, date] = {}
    transition_reports: set[str] = set()
    for fact in facts:
        if is_annual_report_duration(fact):
            ends_in[fact.accession][fact.period.end] += 1
            filed[fact.accession] = max(fact.filed, filed.get(fact.accession, fact.filed))
            if fact.form.startswith(TRANSITION_REPORT_FORM):
                transition_reports.add(fact.accession)
    presented = {accession: _presented_ends(ends) for accession, ends in ends_in.items()}
    reported_on = {max(ends) for accession, ends in presented.items() if accession not in transition_reports}
    accepted: list[date] = []

    def fits(end: date) -> bool:
        return all(abs((end - other).days) >= ANNUAL_SPAN_MIN_DAYS for other in accepted)

    def recasts_a_reported_year(end: date) -> bool:
        return end not in reported_on and any(
            FY_END_TOLERANCE_DAYS < abs((end - other).days) <= RECAST_YEAR_MAX_SHIFT_DAYS and fits(other)
            for other in reported_on)

    for accession in sorted(presented, key=lambda each: (max(presented[each]), filed[each]), reverse=True):
        counts = ends_in[accession]
        for end in sorted(presented[accession], key=lambda each: (each in reported_on, counts[each], each), reverse=True):
            if fits(end) and not recasts_a_reported_year(end):
                accepted.append(end)
    return sorted(accepted, reverse=True)


def _most_common_instant_end(facts: Sequence[Fact]) -> list[date]:
    ends = [f.period.end for f in facts if f.form.startswith(ANNUAL_REPORT_FORM) and f.period.is_instant]
    if not ends:
        return []
    month, day = Counter((d.month, d.day) for d in ends).most_common(1)[0][0]
    return [max(d for d in ends if (d.month, d.day) == (month, day))]


def _runs(ends: Sequence[date]) -> list[tuple[date, date]]:
    """The latest and the first year end of each run of years that share one, newest first."""
    runs: list[tuple[date, date]] = []
    for end in ends:
        if runs and years_between(end, runs[-1][0]) is not None:
            runs[-1] = (runs[-1][0], end)
        else:
            runs.append((end, end))
    return runs


def _calendar_label(reference_end: date) -> int:
    if reference_end.month == 1 and reference_end.day <= EARLY_JANUARY_LAST_DAY:
        return reference_end.year - 1
    return reference_end.year


def _annual_reports(facts: Sequence[Fact]) -> dict[str, _AnnualReport]:
    reports: dict[str, _AnnualReport] = {}
    for fact in facts:
        if not is_annual_report_duration(fact) or fact.form.startswith(TRANSITION_REPORT_FORM):
            continue
        known = reports.get(fact.accession, _AnnualReport(fact.period.end, fact.filed))
        reports[fact.accession] = _AnnualReport(max(known.end, fact.period.end), max(known.filed, fact.filed))
    return reports


def _stated_label(
    reports: Mapping[str, _AnnualReport], reported_fiscal_years: Mapping[str, int], reference: FiscalYearReference,
) -> int | None:
    votes: list[tuple[int, date]] = []
    for accession, report in reports.items():
        stated = reported_fiscal_years.get(accession)
        years_back = years_between(report.end, reference.end) if _holds(reference, report.end) else None
        if stated is not None and years_back is not None:
            votes.append((stated + years_back, report.filed))
    if not votes:
        return None
    counts = Counter(label for label, _ in votes)
    most = max(counts.values())
    return max((vote for vote in votes if counts[vote[0]] == most), key=lambda vote: vote[1])[0]


def fiscal_year_reference(
    facts: Sequence[Fact], reported_fiscal_years: Mapping[str, int] = NO_REPORTED_FISCAL_YEARS
) -> FiscalYearReference | None:
    runs = _runs(_full_year_ends(facts) or _most_common_instant_end(facts))
    reports = _annual_reports(facts)
    references: list[FiscalYearReference] = []
    for position, (end, since) in enumerate(runs):
        reference = FiscalYearReference(end, _calendar_label(end), since if position < len(runs) - 1 else None)
        label = _stated_label(reports, reported_fiscal_years, reference)
        if label is None:
            label = reference.label
        if references:
            newer = references[-1]
            label = min(label, newer.label - years_between(newer.since, newer.end) - 1)
        references.append(replace(reference, label=label))
    found = None
    for reference in reversed(references):
        found = replace(reference, earlier=found)
    return found


def _holds(reference: FiscalYearReference, end: date) -> bool:
    return reference.since is None or (end - reference.since).days >= -FY_END_TOLERANCE_DAYS


def reference_at(end: date, reference: FiscalYearReference) -> FiscalYearReference | None:
    """The years `end` falls among, or nothing when it falls between two year ends that differ."""
    if _holds(reference, end):
        return reference
    earlier = reference.earlier
    if (end - earlier.end).days > FY_END_TOLERANCE_DAYS:
        return None
    return reference_at(end, earlier)


def fiscal_year_of(end: date, reference: FiscalYearReference) -> int | None:
    found = reference_at(end, reference)
    years = None if found is None else years_between(found.end, end)
    return None if years is None else found.label + years

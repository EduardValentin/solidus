from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType

from research_data.domain.periods import is_annual
from research_data.domain.records import Fact, Filing

FY_END_TOLERANCE_DAYS = 10
EARLY_JANUARY_LAST_DAY = 10
DAYS_PER_YEAR = 365.25
ANNUAL_REPORT_FORM = "10-K"
QUARTERLY_REPORT_FORM = "10-Q"
NO_REPORTED_FISCAL_YEARS: Mapping[str, int] = MappingProxyType({})


@dataclass(frozen=True)
class FiscalYearReference:
    end: date
    label: int


@dataclass(frozen=True)
class _AnnualReport:
    end: date
    filed: date


def _is_annual_report_fact(fact: Fact) -> bool:
    return fact.form.startswith(ANNUAL_REPORT_FORM) and (
        fact.period.is_instant or is_annual(fact.period)
    )


def _is_annual_report_duration(fact: Fact) -> bool:
    return fact.form.startswith(ANNUAL_REPORT_FORM) and not fact.period.is_instant and is_annual(fact.period)


def _shift_years(anchor: date, years: int) -> date:
    try:
        return anchor.replace(year=anchor.year + years)
    except ValueError:
        return anchor.replace(year=anchor.year + years, day=28)


def _years_from(reference_end: date, end: date) -> int | None:
    offset = round((end - reference_end).days / DAYS_PER_YEAR)
    if abs((end - _shift_years(reference_end, offset)).days) > FY_END_TOLERANCE_DAYS:
        return None
    return offset


def _reference_end(facts: Sequence[Fact]) -> date | None:
    annual_ends = [f.period.end for f in facts if _is_annual_report_duration(f)]
    if annual_ends:
        return max(annual_ends)
    instant_ends = [
        f.period.end for f in facts
        if f.form.startswith(ANNUAL_REPORT_FORM) and f.period.is_instant
    ]
    if not instant_ends:
        return None
    month, day = Counter((d.month, d.day) for d in instant_ends).most_common(1)[0][0]
    return max(d for d in instant_ends if (d.month, d.day) == (month, day))


def _calendar_label(reference_end: date) -> int:
    if reference_end.month == 1 and reference_end.day <= EARLY_JANUARY_LAST_DAY:
        return reference_end.year - 1
    return reference_end.year


def _annual_reports(facts: Sequence[Fact]) -> dict[str, _AnnualReport]:
    reports: dict[str, _AnnualReport] = {}
    for fact in facts:
        if not _is_annual_report_duration(fact):
            continue
        known = reports.get(fact.accession, _AnnualReport(fact.period.end, fact.filed))
        reports[fact.accession] = _AnnualReport(max(known.end, fact.period.end), max(known.filed, fact.filed))
    return reports


def _stated_label(
    facts: Sequence[Fact], reported_fiscal_years: Mapping[str, int], reference_end: date
) -> int | None:
    votes: list[tuple[int, date]] = []
    for accession, report in _annual_reports(facts).items():
        stated = reported_fiscal_years.get(accession)
        offset = _years_from(reference_end, report.end)
        if stated is not None and offset is not None:
            votes.append((stated - offset, report.filed))
    if not votes:
        return None
    counts = Counter(label for label, _ in votes)
    most = max(counts.values())
    return max((vote for vote in votes if counts[vote[0]] == most), key=lambda vote: vote[1])[0]


def fiscal_year_reference(
    facts: Sequence[Fact], reported_fiscal_years: Mapping[str, int] = NO_REPORTED_FISCAL_YEARS
) -> FiscalYearReference | None:
    end = _reference_end(facts)
    if end is None:
        return None
    label = _stated_label(facts, reported_fiscal_years, end)
    return FiscalYearReference(end, _calendar_label(end) if label is None else label)


def fiscal_year_of(end: date, reference: FiscalYearReference) -> int | None:
    offset = _years_from(reference.end, end)
    return None if offset is None else reference.label + offset


def _most_common(dates: Sequence[date]) -> date:
    counts = Counter(dates)
    return max(counts, key=lambda day: (counts[day], day))


def _ends_by_year(labelled: Sequence[tuple[int, Fact]]) -> dict[int, list[date]]:
    ends: dict[int, list[date]] = defaultdict(list)
    for year, fact in labelled:
        ends[year].append(fact.period.end)
    return ends


class UnknownFiscalYear(KeyError):
    pass


class AnnualFacts:
    def __init__(
        self, facts: Sequence[Fact], years: int,
        reported_fiscal_years: Mapping[str, int] = NO_REPORTED_FISCAL_YEARS,
    ):
        self.reference = fiscal_year_reference(facts, reported_fiscal_years)
        self._concepts = frozenset(fact.concept for fact in facts)
        durations, instants = self._candidates(facts)
        duration_ends, instant_ends = _ends_by_year(durations), _ends_by_year(instants)
        self._year_ends = {
            year: _most_common(duration_ends.get(year) or instant_ends[year])
            for year in {*duration_ends, *instant_ends}
        }
        self._labelled = [
            *durations, *((year, fact) for year, fact in instants if fact.period.end == self._year_ends[year])
        ]
        self.fiscal_years = sorted(self._year_ends)[-years:]

    def _candidates(self, facts: Sequence[Fact]) -> tuple[list[tuple[int, Fact]], list[tuple[int, Fact]]]:
        durations: list[tuple[int, Fact]] = []
        instants: list[tuple[int, Fact]] = []
        if self.reference is None:
            return durations, instants
        for fact in facts:
            if not _is_annual_report_fact(fact):
                continue
            year = fiscal_year_of(fact.period.end, self.reference)
            if year is not None:
                (instants if fact.period.is_instant else durations).append((year, fact))
        return durations, instants

    def carries(self, concept: str) -> bool:
        return concept in self._concepts

    def values(self, concept: str) -> dict[int, float]:
        window = set(self.fiscal_years)
        concept_facts = [(year, fact) for year, fact in self._labelled if fact.concept == concept]
        if not concept_facts:
            return {}
        latest = max(concept_facts, key=lambda row: (row[1].period.end, row[1].filed))[1]
        rows = sorted(
            ((year, fact.filed, fact.value) for year, fact in concept_facts
             if fact.unit == latest.unit and year in window),
            key=lambda row: (row[0], row[1]),
        )
        return {year: value for year, _, value in rows}

    def period_end(self, fiscal_year: int) -> date:
        if fiscal_year not in self._year_ends:
            raise UnknownFiscalYear(f"fiscal year {fiscal_year} has no annual report facts")
        return self._year_ends[fiscal_year]

    def annual_report_accessions(self) -> dict[int, str]:
        window = set(self.fiscal_years)
        earliest: dict[int, Fact] = {}
        for year, fact in self._labelled:
            if year not in window or fact.form != ANNUAL_REPORT_FORM or fact.period.is_instant:
                continue
            if year not in earliest or fact.filed < earliest[year].filed:
                earliest[year] = fact
        return {year: fact.accession for year, fact in sorted(earliest.items())}


def filings_to_read(annual: AnnualFacts, facts: Sequence[Fact], filings: Sequence[Filing]) -> dict[str, int]:
    fiscal_year_by_accession = {accession: year for year, accession in annual.annual_report_accessions().items()}
    if not fiscal_year_by_accession:
        return {}
    latest_year = max(fiscal_year_by_accession.values())
    latest_accession = next(a for a, year in fiscal_year_by_accession.items() if year == latest_year)
    latest_filed = min(fact.filed for fact in facts if fact.accession == latest_accession)
    for filing in filings:
        if filing.form == QUARTERLY_REPORT_FORM and filing.filed > latest_filed:
            fiscal_year_by_accession[filing.accession] = latest_year + 1
    return fiscal_year_by_accession

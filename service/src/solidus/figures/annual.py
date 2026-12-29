from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from itertools import pairwise

from solidus.figures.fiscal_years import (
    ANNUAL_REPORT_FORM,
    fiscal_year_of,
    fiscal_year_reference,
    is_annual_report_duration,
    NO_REPORTED_FISCAL_YEARS,
    reference_at,
    years_between,
)
from solidus.kernel.facade import Fact, Filing, YearEndChange

QUARTERLY_REPORT_FORM = "10-Q"


def _is_annual_report_fact(fact: Fact) -> bool:
    return is_annual_report_duration(fact) or fact.form.startswith(ANNUAL_REPORT_FORM) and fact.period.is_instant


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
        moved = self.reference is not None and self.reference.earlier is not None
        self._year_ends = {
            year: _most_common(duration_ends.get(year) or instant_ends[year])
            for year in (duration_ends if moved else {*duration_ends, *instant_ends})
        }
        self._labelled = [
            *durations, *((year, fact) for year, fact in instants if fact.period.end == self._year_ends.get(year))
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

    def confirms_instants(self, fiscal_year: int, amounts: Mapping[str, float]) -> bool:
        accession = self.annual_report_accessions().get(fiscal_year)
        if not accession:
            return False
        shown = {(f.concept, f.value) for year, f in self._labelled
                 if year == fiscal_year and f.accession == accession and f.period.is_instant
                 and f.unit == "USD" and f.concept in amounts}
        return shown == set(amounts.items())

    def period_end(self, fiscal_year: int) -> date:
        if fiscal_year not in self._year_ends:
            raise UnknownFiscalYear(f"fiscal year {fiscal_year} has no annual report facts")
        return self._year_ends[fiscal_year]

    def year_before(self, fiscal_year: int) -> int | None:
        """The fiscal year that ended twelve months earlier; nothing when the year end moved in between."""
        before = fiscal_year - 1
        apart = years_between(self._year_ends[before], self.period_end(fiscal_year)) if before in self._year_ends else None
        return before if apart == 1 else None

    def year_end_changes(self) -> list[YearEndChange]:
        return [
            YearEndChange(before, self._year_ends[before], after, self._start_of(after), self._year_ends[after])
            for before, after in pairwise(self.fiscal_years)
            if reference_at(self._year_ends[before], self.reference) != reference_at(self._year_ends[after], self.reference)
        ]

    def _start_of(self, fiscal_year: int) -> date:
        end = self._year_ends[fiscal_year]
        return _most_common([fact.period.start for _, fact in self._labelled
                             if fact.period.end == end and not fact.period.is_instant])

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

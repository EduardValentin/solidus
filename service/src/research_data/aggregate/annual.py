from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from research_data.domain.periods import is_annual
from research_data.domain.records import Fact

FY_END_TOLERANCE_DAYS = 10
EARLY_JANUARY_LAST_DAY = 10
DAYS_PER_YEAR = 365.25
ANNUAL_REPORT_FORM = "10-K"


def _is_annual_report_fact(fact: Fact) -> bool:
    return fact.form.startswith(ANNUAL_REPORT_FORM) and (
        fact.period.is_instant or is_annual(fact.period)
    )


def _shift_years(anchor: date, years: int) -> date:
    try:
        return anchor.replace(year=anchor.year + years)
    except ValueError:
        return anchor.replace(year=anchor.year + years, day=28)


def fiscal_year_reference(facts: Sequence[Fact]) -> date | None:
    annual_ends = [
        f.period.end for f in facts
        if f.form.startswith(ANNUAL_REPORT_FORM) and not f.period.is_instant and is_annual(f.period)
    ]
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


def fiscal_year_of(end: date, reference: date) -> int | None:
    reference_label = reference.year
    if reference.month == 1 and reference.day <= EARLY_JANUARY_LAST_DAY:
        reference_label -= 1
    offset = round((end - reference).days / DAYS_PER_YEAR)
    expected_end = _shift_years(reference, offset)
    if abs((end - expected_end).days) > FY_END_TOLERANCE_DAYS:
        return None
    return reference_label + offset


class AnnualFacts:
    def __init__(self, facts: Sequence[Fact], years: int):
        self.reference = fiscal_year_reference(facts)
        self._labelled = self._label_annual_facts(facts)
        labelled_years = {year for year, _ in self._labelled}
        self.fiscal_years = sorted(labelled_years)[-years:]

    def _label_annual_facts(self, facts: Sequence[Fact]) -> list[tuple[int, Fact]]:
        if self.reference is None:
            return []
        labelled = []
        for fact in facts:
            if not _is_annual_report_fact(fact):
                continue
            year = fiscal_year_of(fact.period.end, self.reference)
            if year is not None:
                labelled.append((year, fact))
        return labelled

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
        return max(fact.period.end for year, fact in self._labelled if year == fiscal_year)

    def annual_report_accessions(self) -> dict[int, str]:
        window = set(self.fiscal_years)
        earliest: dict[int, Fact] = {}
        for year, fact in self._labelled:
            if year not in window or fact.form != ANNUAL_REPORT_FORM or fact.period.is_instant:
                continue
            if year not in earliest or fact.filed < earliest[year].filed:
                earliest[year] = fact
        return {year: fact.accession for year, fact in sorted(earliest.items())}

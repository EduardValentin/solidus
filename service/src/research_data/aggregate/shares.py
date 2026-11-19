from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from fractions import Fraction

from research_data.aggregate.annual import ANNUAL_REPORT_FORM, AnnualFacts, fiscal_year_of, fiscal_year_reference
from research_data.domain.line_items import REGISTRY
from research_data.domain.periods import is_annual
from research_data.domain.records import Fact, LineItemValue

SPLIT_DETECTION_TOLERANCE = 0.2
COVER_PAGE_MAX_LAG_DAYS = 150
SPLIT_RATIO_MAX_DENOMINATOR = 20
DILUTED_SHARES_CONCEPT = REGISTRY["diluted_shares"].defaults[0]
COVER_PAGE_CONCEPT = "dei:EntityCommonStockSharesOutstanding"
SHARE_UNIT = "shares"


@dataclass(frozen=True)
class _SplitEvent:
    filed: date
    ratio: float


@dataclass(frozen=True)
class _CoverCount:
    instant: date
    value: float
    filed: date


def _is_annual_report_share_fact(fact: Fact, concept: str) -> bool:
    return fact.concept == concept and fact.unit == SHARE_UNIT and fact.form.startswith(ANNUAL_REPORT_FORM)


def _share_facts_by_year(facts: Sequence[Fact]) -> dict[int, list[tuple[date, float]]]:
    reference = fiscal_year_reference(facts)
    by_year: dict[int, list[tuple[date, float]]] = {}
    if reference is None:
        return by_year
    for fact in facts:
        if not _is_annual_report_share_fact(fact, DILUTED_SHARES_CONCEPT):
            continue
        if not (fact.period.is_instant or is_annual(fact.period)):
            continue
        fiscal_year = fiscal_year_of(fact.period.end, reference)
        if fiscal_year is not None:
            by_year.setdefault(fiscal_year, []).append((fact.filed, fact.value))
    for rows in by_year.values():
        rows.sort()
    return by_year


def _split_events(by_year: Mapping[int, list[tuple[date, float]]]) -> list[_SplitEvent]:
    ratios_by_filing: dict[date, list[float]] = {}
    for rows in by_year.values():
        for (_, earlier), (later_filed, later) in zip(rows, rows[1:]):
            if earlier > 0:
                ratios_by_filing.setdefault(later_filed, []).append(later / earlier)
    events = []
    for filed in sorted(ratios_by_filing):
        ratios = sorted(ratios_by_filing[filed])
        median = ratios[len(ratios) // 2]
        if abs(median - 1.0) > SPLIT_DETECTION_TOLERANCE:
            events.append(_SplitEvent(filed, median))
    return events


def _split_factor_for_filing(filed: date, events: Sequence[_SplitEvent]) -> float:
    factor = 1.0
    for event in events:
        if filed < event.filed:
            factor *= event.ratio
    return factor


def _split_adjustment_factors(
    by_year: Mapping[int, list[tuple[date, float]]], events: Sequence[_SplitEvent]
) -> dict[int, float]:
    return {fiscal_year: _split_factor_for_filing(rows[-1][0], events) for fiscal_year, rows in by_year.items()}


def _cover_page_counts(facts: Sequence[Fact], year_ends: Mapping[int, date]) -> dict[int, _CoverCount]:
    cover_facts = sorted((f for f in facts if _is_annual_report_share_fact(f, COVER_PAGE_CONCEPT)),
                         key=lambda f: f.filed)
    by_instant = {fact.period.end: fact for fact in cover_facts}
    pairings = []
    for fiscal_year, year_end in year_ends.items():
        for instant in by_instant:
            lag = (instant - year_end).days
            if abs(lag) <= COVER_PAGE_MAX_LAG_DAYS:
                pairings.append((0 if lag >= 0 else 1, abs(lag), fiscal_year, instant))
    counts: dict[int, _CoverCount] = {}
    claimed: set[date] = set()
    for _, _, fiscal_year, instant in sorted(pairings):
        if fiscal_year in counts or instant in claimed:
            continue
        claimed.add(instant)
        fact = by_instant[instant]
        counts[fiscal_year] = _CoverCount(instant, fact.value, fact.filed)
    return counts


def cover_page_shares(facts: Sequence[Fact], annual: AnnualFacts) -> list[LineItemValue]:
    year_ends = {fiscal_year: annual.period_end(fiscal_year) for fiscal_year in annual.fiscal_years}
    counts = _cover_page_counts(facts, year_ends)
    values = []
    for fiscal_year, year_end in year_ends.items():
        count = counts.get(fiscal_year)
        if count is None:
            values.append(LineItemValue("shares_outstanding", "FY", fiscal_year, None, year_end, None,
                                        "unmapped", COVER_PAGE_CONCEPT, "no cover-page share count"))
        else:
            values.append(LineItemValue("shares_outstanding", "FY", fiscal_year, None, year_end, count.value,
                                        "resolved", COVER_PAGE_CONCEPT, f"as of {count.instant.isoformat()}"))
    return values


def _split_description(factor: float) -> str:
    ratio = Fraction(factor).limit_denominator(SPLIT_RATIO_MAX_DENOMINATOR)
    return f"restated for a {ratio.numerator}-for-{ratio.denominator} split"


def _restated(value: LineItemValue, factor: float) -> LineItemValue:
    description = _split_description(factor)
    detail = f"{value.detail}; {description}" if value.detail else description
    return replace(value, value=value.value * factor, detail=detail)


def split_adjusted(values: Sequence[LineItemValue], facts: Sequence[Fact]) -> list[LineItemValue]:
    by_year = _share_facts_by_year(facts)
    events = _split_events(by_year)
    if not events:
        return list(values)
    diluted_factors = _split_adjustment_factors(by_year, events)
    cover_year_ends = {v.fiscal_year: v.period_end for v in values
                       if v.line_item == "shares_outstanding" and v.period_type == "FY"}
    cover_counts = _cover_page_counts(facts, cover_year_ends)

    def factor_for(value: LineItemValue) -> float:
        if value.value is None or value.period_type != "FY":
            return 1.0
        if value.line_item == "diluted_shares":
            return diluted_factors.get(value.fiscal_year, 1.0)
        if value.line_item == "shares_outstanding" and value.fiscal_year in cover_counts:
            return _split_factor_for_filing(cover_counts[value.fiscal_year].filed, events)
        return 1.0

    adjusted = []
    for value in values:
        factor = factor_for(value)
        adjusted.append(value if factor == 1.0 else _restated(value, factor))
    return adjusted

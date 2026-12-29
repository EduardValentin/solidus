import re
import math
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from fractions import Fraction
from itertools import pairwise

from solidus.figures.annual import AnnualFacts
from solidus.figures.fiscal_years import ANNUAL_REPORT_FORM, fiscal_year_of, FiscalYearReference
from solidus.kernel.facade import concepts, Fact, Filing, is_annual, LineItemValue, REGISTRY, Split

SPLIT_DETECTION_TOLERANCE = 0.2
SPLIT_SHAPE_MAX_DENOMINATOR = 5
SPLIT_SHAPE_MAX_NUMERATOR = 100
SPLIT_SHAPE_TOLERANCE = 0.03
DESCRIBED_FACTOR_MAX_DENOMINATOR = 1000
COVER_PAGE_MAX_LAG_DAYS = 150
DILUTED_SHARES = "diluted_shares"
DILUTED_SHARES_CONCEPT = REGISTRY[DILUTED_SHARES].defaults[0]
COVER_PAGE_CONCEPT = "dei:EntityCommonStockSharesOutstanding"
SHARE_UNIT = "shares"
REPORT_FORMS = frozenset({ANNUAL_REPORT_FORM, "10-Q"})
ANNUAL_REPORT_FORMS = (ANNUAL_REPORT_FORM, f"{ANNUAL_REPORT_FORM}/A")
MIXED_BASES_DETAIL = "its tags were last reported on different share bases"


@dataclass(frozen=True)
class SplitEvent:
    filed: date
    ratio: float


@dataclass(frozen=True)
class _CoverCount:
    instant: date
    value: float
    filed: date


def share_tags(expressions: Iterable[str | None]) -> tuple[str, ...]:
    used = dict.fromkeys(concept for expression in expressions if expression for concept in concepts(expression))
    return tuple(used) or (DILUTED_SHARES_CONCEPT,)


def _is_annual_report_share_fact(fact: Fact) -> bool:
    return fact.unit == SHARE_UNIT and fact.form.startswith(ANNUAL_REPORT_FORM)


def _last_annual_reports(facts: Sequence[Fact], reference: FiscalYearReference) -> dict[tuple[str, int], date]:
    last_filed: dict[tuple[str, int], date] = {}
    for fact in facts:
        if not _is_annual_report_share_fact(fact) or not (fact.period.is_instant or is_annual(fact.period)):
            continue
        fiscal_year = fiscal_year_of(fact.period.end, reference)
        if fiscal_year is not None:
            key = (fact.concept, fiscal_year)
            last_filed[key] = max(last_filed.get(key, fact.filed), fact.filed)
    return last_filed


def _observations_by_filing(facts: Sequence[Fact], tags: Collection[str]) -> dict[date, list[tuple[date, float]]]:
    reported = sorted(
        (f for f in facts if f.concept in tags and f.unit == SHARE_UNIT and f.form in REPORT_FORMS),
        key=lambda f: (f.filed, f.accession),
    )
    values_by_period: dict[tuple[str, date | None, date], dict[date, float]] = {}
    for fact in reported:
        values_by_period.setdefault((fact.concept, fact.period.start, fact.period.end), {})[fact.filed] = fact.value
    observations: dict[date, list[tuple[date, float]]] = {}
    for values_by_filing in values_by_period.values():
        for (earlier_filed, earlier), (later_filed, later) in pairwise(values_by_filing.items()):
            if earlier > 0 and later > 0:
                observations.setdefault(later_filed, []).append((earlier_filed, later / earlier))
    return observations


def _split_shape(quotient: float) -> Fraction | None:
    reverse = quotient < 1
    size = 1 / quotient if reverse else quotient
    shapes = [
        Fraction(numerator, denominator) for denominator in range(1, SPLIT_SHAPE_MAX_DENOMINATOR + 1)
        if (numerator := round(size * denominator)) <= SPLIT_SHAPE_MAX_NUMERATOR
    ]
    if not shapes:
        return None
    nearest = min(shapes, key=lambda shape: (abs(size - shape), shape.denominator))
    if abs(size - nearest) > SPLIT_SHAPE_TOLERANCE * nearest:
        return None
    return 1 / nearest if reverse else nearest


def _agreed_shape(shapes: list[Fraction | None]) -> Fraction | None:
    counts = Counter(shape for shape in shapes if shape is not None)
    if not counts:
        return None
    [(shape, count)] = counts.most_common(1)
    return shape if count * 2 > len(shapes) else None


def split_events(facts: Sequence[Fact], tags: Collection[str] = (DILUTED_SHARES_CONCEPT,)) -> list[SplitEvent]:
    events: list[SplitEvent] = []
    observations = _observations_by_filing(facts, tags)
    for filed in sorted(observations):
        shape = _agreed_shape([
            _split_shape(quotient / math.prod(event.ratio for event in events if earlier_filed < event.filed <= filed))
            for earlier_filed, quotient in observations[filed]
        ])
        if shape is not None and abs(shape - 1) > SPLIT_DETECTION_TOLERANCE:
            events.append(SplitEvent(filed, float(shape)))
    return events


def split_factor(filed: date, events: Sequence[SplitEvent]) -> float:
    factor = math.prod(event.ratio for event in events if filed < event.filed)
    return 1.0 if math.isclose(factor, 1.0) else factor


def _cover_page_counts(facts: Sequence[Fact], year_ends: Mapping[int, date]) -> dict[int, _CoverCount]:
    cover_facts = sorted(
        (f for f in facts if f.concept == COVER_PAGE_CONCEPT and _is_annual_report_share_fact(f)),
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


def split_description(factor: float) -> str:
    reverse = factor < 1
    size = Fraction(1 / factor if reverse else factor).limit_denominator(DESCRIBED_FACTOR_MAX_DENOMINATOR)
    new, old = (size.denominator, size.numerator) if reverse else (size.numerator, size.denominator)
    return f"restated for a {new}-for-{old} split"


def is_split_restatement(detail: str) -> bool:
    return re.search(r"restated for a \d+-for-\d+ split", detail) is not None


def matches_price_basis(shares: LineItemValue, splits: Sequence[Split]) -> bool:
    cover = re.match(r"as of (\d{4}-\d{2}-\d{2})", shares.detail)
    as_of = date.fromisoformat(cover[1]) if cover else shares.period_end
    factor = math.prod(split.ratio for split in splits if split.date > as_of)
    if math.isclose(factor, 1.0):
        return not is_split_restatement(shares.detail)
    return split_description(factor) in shares.detail.split("; ")


def split_refusal(company: str, shares: LineItemValue, splits: Iterable[Split],
                  filings: Iterable[Filing]) -> str | None:
    """Why this annual share count cannot be used beside today's price, or None when no split followed its report."""
    if shares.period_end is None or is_split_restatement(shares.detail):
        return None
    filed = [filing.filed for filing in filings
             if filing.form in ANNUAL_REPORT_FORMS and filing.period_end == shares.period_end]
    cutoff = min(filed, default=shares.period_end)
    later = [split.date for split in splits if split.date > cutoff]
    if not later:
        return None
    return (f"{company}'s share count for FY{shares.fiscal_year} is from before the share split of "
            f"{min(later).isoformat()}; collect again after the next quarterly filing")


def _restated(value: LineItemValue, factor: float) -> LineItemValue:
    description = split_description(factor)
    detail = f"{value.detail}; {description}" if value.detail else description
    return replace(value, value=value.value * factor, status="computed", detail=detail)


def split_adjusted(
    values: Sequence[LineItemValue], facts: Sequence[Fact], reference: FiscalYearReference
) -> list[LineItemValue]:
    diluted = [v for v in values if v.line_item == DILUTED_SHARES and v.period_type == "FY" and v.value is not None]
    events = split_events(facts, share_tags(v.expression for v in diluted))
    if not events:
        return list(values)
    last_reports = _last_annual_reports(facts, reference)
    cover_year_ends = {v.fiscal_year: v.period_end for v in values
                       if v.line_item == "shares_outstanding" and v.period_type == "FY"}
    cover_counts = _cover_page_counts(facts, cover_year_ends)

    def factors_for(value: LineItemValue) -> set[float]:
        if value.value is None or value.period_type != "FY":
            return {1.0}
        if value.line_item == DILUTED_SHARES:
            reports = (last_reports.get((concept, value.fiscal_year)) for concept in concepts(value.expression))
            return {split_factor(filed, events) for filed in reports if filed is not None} or {1.0}
        if value.line_item == "shares_outstanding" and value.fiscal_year in cover_counts:
            return {split_factor(cover_counts[value.fiscal_year].filed, events)}
        return {1.0}

    def on_the_current_basis(value: LineItemValue) -> LineItemValue:
        factors = factors_for(value)
        if len(factors) > 1:
            return replace(value, value=None, status="unmapped", detail=MIXED_BASES_DETAIL)
        [factor] = factors
        return value if factor == 1.0 else _restated(value, factor)

    return [on_the_current_basis(value) for value in values]

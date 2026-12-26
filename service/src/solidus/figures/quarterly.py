import math
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from functools import partial
from itertools import pairwise

from solidus.figures.fiscal_years import (
    DAYS_PER_YEAR,
    fiscal_year_of,
    FiscalYearReference,
    FY_END_TOLERANCE_DAYS,
    reference_at,
    years_between,
)
from solidus.figures.shares import DILUTED_SHARES, share_tags, split_description, split_events, split_factor, SplitEvent
from solidus.kernel.facade import concepts, evaluate, Fact, is_annual, LineItemValue, REGISTRY

QUARTERLY_FORMS = frozenset({"10-Q", "10-K"})
ANNUAL_REPORT_FORM = "10-K"
SHORT_DURATION_MAX_DAYS = 130
QUARTER_MIN_DAYS = 60
USUAL_SHARE_OF_STARTS = 0.25
ONE_DAY = timedelta(days=1)
NINE_MONTH_MIN_DAYS = 240
NINE_MONTH_MAX_DAYS = 300
DAYS_PER_QUARTER = DAYS_PER_YEAR / 4
INSTANT_STATEMENTS = frozenset({"balance", "cover"})
WEIGHTED_AVERAGE_ITEMS = frozenset({DILUTED_SHARES})
TRAILING_QUARTERS = 4
ONE_SHARE_BASIS_MAX_SPREAD = 1.5
BROKEN_TRAILING_DETAIL = "the four latest quarters are not twelve months in a row"
YEAR_ROLLED_FORWARD = "last fiscal year plus the year to date, minus the year to date a year earlier"
INCOMPLETE_TRAILING_DETAIL = "fewer than four quarters with a value"
MIXED_SHARE_BASES_DETAIL = "the quarterly share counts differ by half or more and may not be on one share basis"
YEAR_LESS_NINE_MONTHS = "full year minus the first nine months"
YEAR_LESS_THREE_QUARTERS = "full year minus the first three quarters"
YEAR_TO_DATE_LESS_EARLIER = "year to date minus earlier quarters"

Label = tuple[int, int]


@dataclass(frozen=True)
class _Quarter:
    fiscal_year: int
    number: int
    end: date
    start: date | None = None
    days_off_calendar: float = 0.0


@dataclass(frozen=True)
class _Figure:
    value: float
    derivation: str = ""


@dataclass(frozen=True)
class _NineMonths:
    value: float
    derivation: str
    quarters: tuple[Fact, ...] = ()


@dataclass(frozen=True)
class _Vintage:
    year: Fact
    nine_months: _NineMonths | None


ConceptValue = Callable[[list[Fact], _Quarter], _Figure | None]


def _days(fact: Fact) -> int | None:
    return None if fact.period.days is None else fact.period.days + 1


def _latest(facts: list[Fact]) -> Fact | None:
    return max(facts, key=lambda f: (f.filed, f.accession, f.period.end), default=None)


def _short_duration_fact(facts: list[Fact]) -> Fact | None:
    candidates = [f for f in facts if 0 < (_days(f) or 0) <= SHORT_DURATION_MAX_DAYS]
    if not candidates:
        return None
    shortest = min(_days(f) for f in candidates)
    return _latest([f for f in candidates if _days(f) == shortest])


def _filed_by(facts: list[Fact], filed: date) -> list[Fact]:
    return [f for f in facts if f.filed <= filed]


def _quarter_start(facts: Sequence[Fact], end: date) -> date | None:
    """The first day of the shortest period most lines report to `end`; nothing when no line reports a quarter alone."""
    starts = Counter(f.period.start for f in facts if f.period.end == end and f.form in QUARTERLY_FORMS
                     and QUARTER_MIN_DAYS <= (_days(f) or 0) <= SHORT_DURATION_MAX_DAYS)
    if not starts:
        return None
    usual = max(starts.values())
    return max(start for start, count in starts.items() if count >= USUAL_SHARE_OF_STARTS * usual)


def _is_longer_than(quarter: _Quarter, fact: Fact) -> bool:
    return quarter.start is not None and (quarter.start - fact.period.start).days > FY_END_TOLERANCE_DAYS


def _period_facts(facts: list[Fact], end: date) -> list[Fact]:
    return [f for f in facts if f.period.end == end and f.form in QUARTERLY_FORMS]


def _fiscal_year_facts(exact: list[Fact]) -> list[Fact]:
    return [
        f for f in exact
        if f.form == ANNUAL_REPORT_FORM and is_annual(f.period)
    ]


def _fiscal_year_fact(exact: list[Fact]) -> Fact | None:
    return _latest(_fiscal_year_facts(exact))


def _standalone_quarters_before(facts: list[Fact], fiscal_start: date, end: date) -> list[Fact] | None:
    quarters = []
    quarter_start = fiscal_start
    for _ in range(3):
        quarter = _short_duration_fact([f for f in facts if f.period.start == quarter_start and f.period.end < end])
        if quarter is None:
            return None
        quarters.append(quarter)
        quarter_start = quarter.period.end + timedelta(days=1)
    return quarters


def _three_quarters(quarters: Sequence[Fact]) -> _NineMonths:
    return _NineMonths(sum(q.value for q in quarters), YEAR_LESS_THREE_QUARTERS, tuple(quarters))


def _first_nine_months(facts: list[Fact], fiscal_start: date, end: date) -> _NineMonths | None:
    year_to_date = _latest([
        f for f in facts
        if f.period.start == fiscal_start and f.period.end < end
        and NINE_MONTH_MIN_DAYS <= (_days(f) or 0) <= NINE_MONTH_MAX_DAYS
    ])
    if year_to_date is not None:
        return _NineMonths(year_to_date.value, YEAR_LESS_NINE_MONTHS)
    quarters = _standalone_quarters_before(facts, fiscal_start, end)
    return None if quarters is None else _three_quarters(quarters)


def _refiled_quarters(facts: list[Fact], quarters: tuple[Fact, ...], after: date, by: date) -> _NineMonths | None:
    refiled = [_latest([f for f in facts if f.period == q.period and after < f.filed <= by]) for q in quarters]
    return None if None in refiled else _three_quarters(refiled)


def _nine_months_known_at(facts: list[Fact], year: Fact, end: date, earlier: _Vintage | None) -> _NineMonths | None:
    nine_months = _first_nine_months(_filed_by(facts, year.filed), year.period.start, end)
    previous = earlier.nine_months if earlier is not None else None
    if nine_months is None or nine_months.derivation != YEAR_LESS_THREE_QUARTERS or previous is None \
            or not previous.quarters:
        return nine_months
    return _refiled_quarters(facts, previous.quarters, earlier.year.filed, year.filed) or previous


def _vintages(facts: list[Fact], exact: list[Fact], end: date) -> list[_Vintage]:
    vintages: list[_Vintage] = []
    for year in sorted(_fiscal_year_facts(exact), key=lambda f: (f.filed, f.accession)):
        earlier = vintages[-1] if vintages else None
        vintages.append(_Vintage(year, _nine_months_known_at(facts, year, end, earlier)))
    return vintages


def _same_nine_months(current: _Vintage, earlier: _Vintage) -> bool:
    return earlier.nine_months is not None and current.nine_months.value == earlier.nine_months.value


def _belongs_together(vintages: list[_Vintage], index: int) -> bool:
    current = vintages[index]
    if current.nine_months is None:
        return False
    if index == 0:
        return True
    earlier = vintages[index - 1]
    return current.year.value == earlier.year.value or not _same_nine_months(current, earlier)


def _first_of_its_vintage(vintages: list[_Vintage], index: int) -> int:
    while index > 0 and vintages[index].year.value == vintages[index - 1].year.value \
            and _same_nine_months(vintages[index], vintages[index - 1]):
        index -= 1
    return index


def _vintage_derivation(vintages: list[_Vintage], chosen: int) -> str:
    derivation = vintages[chosen].nine_months.derivation
    if chosen == len(vintages) - 1:
        return derivation
    origin = _first_of_its_vintage(vintages, chosen)
    if origin == 0:
        return f"{derivation}, both as first reported; the year was later restated"
    restated = vintages[origin].year.filed.isoformat()
    return f"{derivation}, both as restated by {restated}; the year was later restated again"


def _fourth_quarter(facts: list[Fact], exact: list[Fact], end: date) -> _Figure | None:
    vintages = _vintages(facts, exact, end)
    chosen = next((i for i in reversed(range(len(vintages))) if _belongs_together(vintages, i)), None)
    if chosen is None:
        return None
    vintage = vintages[chosen]
    return _Figure(vintage.year.value - vintage.nine_months.value, _vintage_derivation(vintages, chosen))


def _flow_value(facts: list[Fact], quarter: _Quarter) -> _Figure | None:
    exact = _period_facts(facts, quarter.end)
    short = _short_duration_fact(exact)
    if short is not None:
        return None if _is_longer_than(quarter, short) else _Figure(short.value)

    if quarter.number == 4:
        return _fourth_quarter(facts, exact, quarter.end)

    current_ytd = _latest([f for f in exact if (_days(f) or 0) > SHORT_DURATION_MAX_DAYS])
    if current_ytd is None:
        return None
    if quarter.number == 1:
        return None if _is_longer_than(quarter, current_ytd) else _Figure(current_ytd.value)
    previous_ytd = max(
        (f for f in facts if f.period.start == current_ytd.period.start and f.period.end < quarter.end),
        key=lambda f: (f.period.end, f.filed),
        default=None,
    )
    if previous_ytd is None or _days(current_ytd) - _days(previous_ytd) > SHORT_DURATION_MAX_DAYS:
        return None
    return _Figure(current_ytd.value - previous_ytd.value, YEAR_TO_DATE_LESS_EARLIER)


def _with_restatement(figure: _Figure, factors: list[float]) -> _Figure:
    factor = next((f for f in factors if f != 1.0), None)
    if factor is None:
        return figure
    note = split_description(factor)
    return replace(figure, derivation=f"{figure.derivation}; {note}" if figure.derivation else note)


def _on_current_basis(facts: list[Fact], splits: Sequence[SplitEvent]) -> dict[Fact, float]:
    factors = {}
    for fact in facts:
        factor = split_factor(fact.filed, splits)
        factors[replace(fact, value=fact.value * factor)] = factor
    return factors


def _average_value(facts: list[Fact], quarter: _Quarter, splits: Sequence[SplitEvent]) -> _Figure | None:
    factors = _on_current_basis(facts, splits)
    facts = list(factors)
    exact = _period_facts(facts, quarter.end)
    short = _short_duration_fact(exact)
    if short is not None and short.value > 0:
        return _with_restatement(_Figure(short.value), [factors[short]])
    if quarter.number != 4:
        return None

    annual = _fiscal_year_fact(exact)
    if annual is None or annual.value <= 0:
        return None
    prior_quarters = _standalone_quarters_before(_filed_by(facts, annual.filed), annual.period.start, quarter.end)
    if prior_quarters is None or any(prior.value <= 0 for prior in prior_quarters):
        return None
    prior_weighted_shares = sum(prior.value * _days(prior) for prior in prior_quarters)
    fourth_quarter_days = _days(annual) - sum(_days(prior) for prior in prior_quarters)
    if fourth_quarter_days <= 0:
        return None
    fourth_quarter_shares = (annual.value * _days(annual) - prior_weighted_shares) / fourth_quarter_days
    if fourth_quarter_shares <= 0:
        return None
    figure = _Figure(fourth_quarter_shares, YEAR_LESS_THREE_QUARTERS)
    return _with_restatement(figure, [factors[f] for f in (annual, *prior_quarters)])


def _instant_value(facts: list[Fact], quarter: _Quarter) -> _Figure | None:
    latest = _latest(_period_facts(facts, quarter.end))
    return None if latest is None else _Figure(latest.value)


def _value_rule(line_item: str, splits: Sequence[SplitEvent]) -> ConceptValue:
    if line_item in WEIGHTED_AVERAGE_ITEMS:
        return partial(_average_value, splits=splits)
    if REGISTRY[line_item].statement in INSTANT_STATEMENTS:
        return _instant_value
    return _flow_value


def _following_year_end(end: date, year_ends: list[date], reference: FiscalYearReference) -> date:
    filed = next((year_end for year_end in year_ends if year_end > end), None)
    if filed is not None and (filed - end).days < DAYS_PER_YEAR:
        return filed
    latest = (reference_at(end, reference) or reference).end
    years_ahead = math.ceil((end - latest).days / DAYS_PER_YEAR)
    return latest + timedelta(days=round(years_ahead * DAYS_PER_YEAR))


def _label(end: date, year_ends: list[date], reference: FiscalYearReference) -> _Quarter | None:
    fiscal_year = fiscal_year_of(end, reference)
    if fiscal_year is not None:
        return _Quarter(fiscal_year, 4, end)
    year_end = _following_year_end(end, year_ends, reference)
    fiscal_year = fiscal_year_of(year_end, reference)
    quarters_left = (year_end - end).days / DAYS_PER_QUARTER
    number = 4 - round(quarters_left)
    if fiscal_year is None or not 1 <= number <= 3:
        return None
    return _Quarter(fiscal_year, number, end,
                    days_off_calendar=abs(quarters_left - round(quarters_left)) * DAYS_PER_QUARTER)


def _filed_year_ends(facts: Sequence[Fact], reference: FiscalYearReference) -> list[date]:
    return sorted({
        f.period.end for f in facts
        if f.form == ANNUAL_REPORT_FORM and is_annual(f.period) and fiscal_year_of(f.period.end, reference) is not None
    })


def _quarter_ends(facts: Sequence[Fact], reference: FiscalYearReference) -> list[_Quarter]:
    year_ends = _filed_year_ends(facts, reference)
    durations_ending = Counter(f.period.end for f in facts if f.form in QUARTERLY_FORMS and not f.period.is_instant)

    def displaces(later: _Quarter, kept: _Quarter) -> bool:
        if (later.end - kept.end).days > FY_END_TOLERANCE_DAYS:
            return later.days_off_calendar < kept.days_off_calendar
        return durations_ending[later.end] >= durations_ending[kept.end]

    by_label: dict[Label, _Quarter] = {}
    for end in sorted({*durations_ending, *year_ends}):
        quarter = _label(end, year_ends, reference)
        if quarter is None:
            continue
        label = (quarter.fiscal_year, quarter.number)
        kept = by_label.get(label)
        if kept is None or displaces(quarter, kept):
            by_label[label] = replace(quarter, start=_quarter_start(facts, end))
    return sorted(by_label.values(), key=lambda quarter: quarter.end)


def _quarter_value(line_item: str, expression: str, quarter: _Quarter, figures: dict[str, _Figure]) -> LineItemValue:
    value = evaluate(expression, {concept: figure.value for concept, figure in figures.items()})
    if value is None:
        missing = next(c for c in concepts(expression) if c not in figures)
        status, detail = "unmapped", f"no quarterly value for {missing}"
    else:
        detail = next((figures[c].derivation for c in concepts(expression) if figures[c].derivation), "")
        status = "resolved" if len(concepts(expression)) == 1 and not detail else "computed"
    return LineItemValue(line_item, "Q", quarter.fiscal_year, quarter.number, quarter.end,
                         value, status, expression, detail)


def quarterly_values(
    *,
    facts: Sequence[Fact],
    expressions_by_item: Mapping[str, str],
    reference: FiscalYearReference,
    quarters: int = 8,
) -> list[LineItemValue]:
    used = {c for expression in expressions_by_item.values() for c in concepts(expression)}
    relevant = [f for f in facts if f.concept in used]
    quarter_ends = _quarter_ends(relevant, reference)[-quarters:]
    splits = split_events(facts, share_tags([expressions_by_item.get(DILUTED_SHARES)]))
    results: list[LineItemValue] = []
    for line_item, expression in expressions_by_item.items():
        unit = REGISTRY[line_item].unit
        value_of = _value_rule(line_item, splits)
        facts_by_concept = {
            c: [f for f in relevant if f.concept == c and f.unit == unit] for c in concepts(expression)
        }
        for quarter in quarter_ends:
            figures = {}
            for concept, concept_facts in facts_by_concept.items():
                value = value_of(concept_facts, quarter)
                if value is not None:
                    figures[concept] = value
            results.append(_quarter_value(line_item, expression, quarter, figures))
    return results


def _labels_ending_at(label: Label, count: int) -> list[Label]:
    fiscal_year, number = label
    labels = []
    for _ in range(count):
        labels.append((fiscal_year, number))
        fiscal_year, number = (fiscal_year, number - 1) if number > 1 else (fiscal_year - 1, 4)
    return labels[::-1]


def _trailing(latest: LineItemValue, value: float | None, detail: str) -> LineItemValue:
    status = "computed" if value is not None else "unmapped"
    return replace(latest, period_type="TTM", value=value, status=status, detail=detail)


def _fiscal_year_value(latest: LineItemValue, annual: LineItemValue) -> LineItemValue:
    return replace(annual, period_type="TTM", fiscal_quarter=4, period_end=latest.period_end, detail="fiscal year value")


def _has_values(window: Sequence[LineItemValue | None]) -> bool:
    return all(v is not None and v.value is not None for v in window)


@dataclass(frozen=True)
class _Window:
    """The four quarters up to the latest one, and the day before the first of them starts, when it is known."""
    quarters: tuple[LineItemValue | None, ...]
    eve: date | None
    is_twelve_months: bool


def _window(
    latest: LineItemValue, labelled: Mapping[Label, LineItemValue], starts: Mapping[date, date | None],
) -> _Window:
    before, *quarters = (labelled.get(label) for label in _labels_ending_at(
        (latest.fiscal_year, latest.fiscal_quarter), TRAILING_QUARTERS + 1))
    if None in quarters:
        return _Window(tuple(quarters), None, False)
    ends = [None if before is None else before.period_end, *(quarter.period_end for quarter in quarters)]
    eves = [None if starts[end] is None else starts[end] - ONE_DAY for end in ends[1:]]
    follows_on = [ended is not None and (eve is None or abs((eve - ended).days) <= FY_END_TOLERANCE_DAYS)
                  for ended, eve in zip(ends, eves)]
    eve = ends[0] if follows_on[0] else eves[0]
    return _Window(tuple(quarters), eve,
                   all(follows_on[1:]) and (eve is None or years_between(eve, latest.period_end) == 1))


def _summed(latest: LineItemValue, window: _Window, annual: LineItemValue | None) -> LineItemValue:
    if _has_values(window.quarters):
        return _trailing(latest, sum(v.value for v in window.quarters), "sum of four quarters")
    if latest.fiscal_quarter == 4 and annual is not None and annual.value is not None:
        return _fiscal_year_value(latest, annual)
    return _trailing(latest, None, INCOMPLETE_TRAILING_DETAIL)


def _year_rolled_forward(facts: Sequence[Fact], end: date) -> float | None:
    """Twelve months to `end` where the quarters have a hole: the last fiscal year, with its opening months exchanged
    for the same months a year later."""
    durations = [f for f in facts if f.form in QUARTERLY_FORMS and not f.period.is_instant]
    year = max((f for f in durations if f.form == ANNUAL_REPORT_FORM and is_annual(f.period)
                and f.period.end < end and (end - f.period.end).days < DAYS_PER_YEAR),
               key=lambda f: (f.period.end, f.filed, f.accession), default=None)
    if year is None:
        return None

    def opening_months(start: date, ended: Callable[[date], bool]) -> Fact | None:
        return _latest([f for f in durations if ended(f.period.end)
                        and abs((f.period.start - start).days) <= FY_END_TOLERANCE_DAYS])

    to_date = opening_months(year.period.end + ONE_DAY, lambda ended: ended == end)
    a_year_earlier = opening_months(year.period.start, lambda ended: years_between(ended, end) == 1)
    return None if to_date is None or a_year_earlier is None else year.value + to_date.value - a_year_earlier.value


def _without_a_run_of_quarters(
    latest: LineItemValue, facts: Sequence[Fact], annual: LineItemValue | None,
) -> LineItemValue:
    if latest.fiscal_quarter == 4 and annual is not None and annual.value is not None:
        return _fiscal_year_value(latest, annual)
    if latest.line_item in WEIGHTED_AVERAGE_ITEMS or latest.expression is None:
        return _trailing(latest, None, BROKEN_TRAILING_DETAIL)
    unit = REGISTRY[latest.line_item].unit
    rolled = {concept: _year_rolled_forward([f for f in facts if f.concept == concept and f.unit == unit],
                                            latest.period_end) for concept in concepts(latest.expression)}
    value = evaluate(latest.expression, {concept: found for concept, found in rolled.items() if found is not None})
    return _trailing(latest, value, BROKEN_TRAILING_DETAIL if value is None else YEAR_ROLLED_FORWARD)


def _duration_weighted(latest: LineItemValue, window: _Window) -> LineItemValue:
    quarters = window.quarters
    if not _has_values(quarters) or any(v.value <= 0 for v in quarters):
        return _trailing(latest, None, INCOMPLETE_TRAILING_DETAIL)
    counts = [v.value for v in quarters]
    if max(counts) >= ONE_SHARE_BASIS_MAX_SPREAD * min(counts):
        return _trailing(latest, None, MIXED_SHARE_BASES_DETAIL)
    if window.eve is None:
        return _trailing(latest, None, f"no quarter end before {quarters[0].period_end} to weigh its days")
    days = [(end - ended).days for ended, end in pairwise([window.eve, *(v.period_end for v in quarters)])]
    weighted = sum(v.value * d for v, d in zip(quarters, days)) / sum(days)
    return _trailing(latest, weighted, "duration-weighted average of four quarters")


def trailing_twelve_months(
    quarters: Sequence[LineItemValue],
    annual: Sequence[LineItemValue],
    facts: Sequence[Fact] = (),
) -> list[LineItemValue]:
    by_item: dict[str, dict[Label, LineItemValue]] = {}
    for value in quarters:
        by_item.setdefault(value.line_item, {})[(value.fiscal_year, value.fiscal_quarter)] = value
    annual_by_year = {(v.line_item, v.fiscal_year): v for v in annual if v.period_type == "FY"}
    starts = {end: _quarter_start(facts, end) for end in {value.period_end for value in quarters}}

    results: list[LineItemValue] = []
    for line_item, labelled in by_item.items():
        latest = max(labelled.values(), key=lambda v: v.period_end)
        if line_item not in WEIGHTED_AVERAGE_ITEMS and REGISTRY[line_item].statement in INSTANT_STATEMENTS:
            results.append(replace(latest, period_type="TTM"))
            continue
        of_the_year = annual_by_year.get((line_item, latest.fiscal_year))
        window = _window(latest, labelled, starts)
        if not window.is_twelve_months:
            results.append(_without_a_run_of_quarters(latest, facts, of_the_year))
        elif line_item in WEIGHTED_AVERAGE_ITEMS:
            results.append(_duration_weighted(latest, window))
        else:
            results.append(_summed(latest, window, of_the_year))
    return results

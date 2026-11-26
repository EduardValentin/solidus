from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from research_data.aggregate.breakdowns import (
    BREAKDOWN_LINE_ITEMS,
    BREAKDOWN_NAMES,
    breakdown_figures,
    member_labels,
)
from research_data.aggregate.corrections import Corrections
from research_data.domain.records import Breakdown, BreakdownMember
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.errors import DatabaseBusy
from research_data.usecases.collect_company import CollectionFailed, derive_company, write_derived
from research_data.usecases.context import ServiceContext

REVENUE = "revenue"
MEMBER_SHAPE = "with a name and a list of tags"


@dataclass(frozen=True)
class BreakdownResult:
    accepted: bool
    reasons: list[str]
    values: dict[int, dict[str, float]]
    labels: dict[str, str]

    def to_dict(self) -> dict:
        return {"accepted": self.accepted, "reasons": list(self.reasons),
                "values": {str(year): dict(members) for year, members in self.values.items()},
                "labels": dict(self.labels)}


def propose_breakdown(
    context: ServiceContext,
    *,
    subject: str,
    ticker: str,
    name: str,
    members: object,
    fiscal_year_from: int | None = None,
    fiscal_year_to: int | None = None,
) -> BreakdownResult:
    try:
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    except InvalidTicker as error:
        return _rejected([str(error)])
    shaped, misshapen = _members(members)
    if misshapen:
        return _rejected(misshapen)
    breakdown = Breakdown(name, REVENUE, shaped, fiscal_year_from, fiscal_year_to)
    malformed = _malformed(breakdown)
    if malformed:
        return _rejected(malformed)
    try:
        derived = derive_company(context, subject=subject, ticker=ticker, extra=Corrections(breakdowns=[breakdown]))
    except CollectionFailed as failure:
        return _rejected([str(failure)])
    years = [year for year in derived.annual.fiscal_years if breakdown.years.covers(year)]
    if not years:
        return _rejected(["the year range covers no collected fiscal year"])
    reports = [r for r in derived.segment_reports(breakdown.line_item) if breakdown.years.covers(r.fiscal_year)]
    figures = breakdown_figures(breakdown, reports)
    labels = {member: label for member, label in member_labels(breakdown, reports).items() if label}
    unmatched = [
        f"{member.name} has no figure in {_years(years)}"
        for member in breakdown.members
        if not any(f.member == member.name and f.value is not None for f in figures)
    ]
    failures = {year: sentence for year, sentence in derived.breakdown_failures.get(breakdown.name, {}).items()
                if breakdown.years.covers(year)}
    reasons = [*unmatched, *(failures[year] for year in sorted(failures))]
    if reasons:
        return _rejected(reasons, labels)
    try:
        write_derived(context, subject, derived, save=Corrections(breakdowns=[breakdown]))
    except DatabaseBusy as error:
        return _rejected([str(error)], labels)
    except Exception as error:
        return _rejected([f"could not store the breakdown: {type(error).__name__}: {error}"], labels)
    values: dict[int, dict[str, float]] = {}
    for figure in figures:
        if figure.value is not None:
            values.setdefault(figure.fiscal_year, {})[figure.member] = figure.value
    return BreakdownResult(True, [], values, labels)


def _rejected(reasons: list[str], labels: dict[str, str] | None = None) -> BreakdownResult:
    return BreakdownResult(False, reasons, {}, labels or {})


def _years(years: Iterable[int]) -> str:
    return ", ".join(str(year) for year in sorted(years))


def _members(members: object) -> tuple[tuple[BreakdownMember, ...], list[str]]:
    if not isinstance(members, Sequence) or isinstance(members, str):
        return (), [f"members must be a list of objects, each {MEMBER_SHAPE}"]
    shaped, reasons = [], []
    for position, member in enumerate(members, start=1):
        if not isinstance(member, Mapping):
            reasons.append(f"member {position} must be an object {MEMBER_SHAPE}")
            continue
        name, tags = member.get("name") or "", member.get("tags") or ()
        if not isinstance(name, str):
            reasons.append(f"member {position}'s name must be text")
            continue
        called = name or f"member {position}"
        if isinstance(tags, str):
            reasons.append(f"{called}'s tags must be a list of text, not one piece of text")
        elif not isinstance(tags, Sequence) or not all(isinstance(tag, str) for tag in tags):
            reasons.append(f"{called}'s tags must be a list of text")
        else:
            shaped.append(BreakdownMember(name, tuple(tags)))
    return tuple(shaped), reasons


def _malformed(breakdown: Breakdown) -> list[str]:
    reasons = []
    if breakdown.name not in BREAKDOWN_NAMES:
        reasons.append(f"{breakdown.name} is not a breakdown; use one of {', '.join(BREAKDOWN_NAMES)}")
    if breakdown.line_item not in BREAKDOWN_LINE_ITEMS:
        reasons.append(f"{breakdown.line_item} cannot be broken down; use one of {', '.join(BREAKDOWN_LINE_ITEMS)}")
    members = breakdown.members
    if not members:
        reasons.append("a breakdown needs at least one member")
    for position, member in enumerate(members, start=1):
        if not member.name:
            reasons.append(f"member {position} has no name")
        if not member.tags:
            reasons.append(f"{_called(position, member)} has no tags")
    names = Counter(member.name for member in members if member.name)
    reasons.extend(f"two members are named {name}" for name, count in names.items() if count > 1)
    reasons.extend(_shared_tags(members))
    return reasons


def _called(position: int, member: BreakdownMember) -> str:
    return member.name or f"member {position}"


def _shared_tags(members: Sequence[BreakdownMember]) -> list[str]:
    first_with: dict[frozenset[str], str] = {}
    reasons = []
    for position, member in enumerate(members, start=1):
        tags = frozenset(member.tags)
        if not tags:
            continue
        if tags in first_with:
            reasons.append(f"{first_with[tags]} and {_called(position, member)} have the same tags")
        else:
            first_with[tags] = _called(position, member)
    return reasons

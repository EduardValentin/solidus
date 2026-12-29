from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial

from solidus.collection.usecases.corrections import Corrections
from solidus.figures.facade import (
    AnnualReportSegments,
    breakdown_figures,
    BREAKDOWN_LINE_ITEMS,
    member_labels,
)
from solidus.kernel.facade import (
    Breakdown,
    BreakdownFigure,
    BreakdownMember,
    BREAKDOWN_NAMES,
    InvalidTicker,
    scope_breakdown,
    ticker_symbol,
)
from solidus.collection.ports.facade import DatabaseBusy
from solidus.collection.usecases.derivation import (
    CollectionFailed,
    derive_company,
    DerivedCompany,
    write_derived,
    WriteRefused,
)
from solidus.collection.usecases.context import ServiceContext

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
    ticker: str,
    name: str,
    members: object,
    fiscal_year_from: int | None = None,
    fiscal_year_to: int | None = None,
    company_only: bool = True,
) -> BreakdownResult:
    try:
        ticker = ticker_symbol(ticker)
    except InvalidTicker as error:
        return _rejected([str(error)])
    shaped, misshapen = _members(members)
    if misshapen:
        return _rejected(misshapen)
    breakdown = scope_breakdown(Breakdown(name, REVENUE, shaped, fiscal_year_from, fiscal_year_to),
                                company_only=company_only)
    malformed = _malformed(breakdown)
    if malformed:
        return _rejected(malformed)
    try:
        derived = derive_company(context, ticker=ticker, extra=Corrections(breakdowns=[breakdown]))
    except CollectionFailed as failure:
        return _rejected([str(failure)])
    if not _years_covered(breakdown, derived):
        return _rejected(["the year range covers no collected fiscal year"])
    labels = _labels(breakdown, derived)
    reasons = _reasons_to_refuse(breakdown, derived)
    if reasons:
        return _rejected(reasons, labels)
    try:
        stored = write_derived(context, derived, save=Corrections(breakdowns=[breakdown]),
                               refusal=partial(_reasons_to_refuse, breakdown))
    except WriteRefused as refused:
        return _rejected(refused.reasons, _labels(breakdown, refused.derived))
    except DatabaseBusy as error:
        return _rejected([str(error)], labels)
    except Exception as error:
        return _rejected([f"could not store the breakdown: {type(error).__name__}: {error}"], labels)
    values: dict[int, dict[str, float]] = {}
    for figure in _figures(breakdown, stored):
        if figure.value is not None:
            values.setdefault(figure.fiscal_year, {})[figure.member] = figure.value
    return BreakdownResult(True, [], values, _labels(breakdown, stored))


def _years_covered(breakdown: Breakdown, derived: DerivedCompany) -> list[int]:
    return [year for year in derived.annual.fiscal_years if breakdown.years.covers(year)]


def _reports(breakdown: Breakdown, derived: DerivedCompany) -> list[AnnualReportSegments]:
    return [r for r in derived.segment_reports(breakdown.line_item) if breakdown.years.covers(r.fiscal_year)]


def _figures(breakdown: Breakdown, derived: DerivedCompany) -> list[BreakdownFigure]:
    return breakdown_figures(breakdown, _reports(breakdown, derived))


def _labels(breakdown: Breakdown, derived: DerivedCompany) -> dict[str, str]:
    return {member: label for member, label in member_labels(breakdown, _reports(breakdown, derived)).items() if label}


def _reasons_to_refuse(breakdown: Breakdown, derived: DerivedCompany) -> list[str]:
    years = _years_covered(breakdown, derived)
    figures = _figures(breakdown, derived)
    unmatched = [
        f"{member.name} has no figure in {_years(years)}"
        for member in breakdown.members
        if not any(f.member == member.name and f.value is not None for f in figures)
    ]
    failures = {year: sentence for year, sentence in derived.breakdown_failures.get(breakdown.name, {}).items()
                if breakdown.years.covers(year)}
    return [*unmatched, *(failures[year] for year in sorted(failures))]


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
    if len(members) < 2:
        reasons.append("a breakdown needs at least two members")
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

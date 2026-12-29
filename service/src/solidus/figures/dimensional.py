from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import chain
from math import isfinite

from solidus.kernel.facade import CalculationArc, InstanceFact, is_annual, Period

# Only disjoint classes with an independent, consolidated parent total qualify.
MEMBER_RULES = {
    "us-gaap:IntangibleAssetsNetExcludingGoodwill": (
        "us-gaap:FiniteLivedIntangibleAssetsByMajorClassAxis", "us-gaap:Assets"),
    "us-gaap:PaymentsToAcquireBusinessesNetOfCashAcquired": (
        "us-gaap:BusinessAcquisitionAxis", "us-gaap:NetCashProvidedByUsedInInvestingActivities"),
}


@dataclass(frozen=True)
class MemberSum:
    value: float
    members: tuple[str, ...]
    parent: str


def precise_members(facts: Sequence[InstanceFact]) -> list[InstanceFact]:
    grouped = defaultdict(list)
    for fact in facts:
        if fact.concept in MEMBER_RULES and len(fact.dimensions) == 1:
            grouped[fact.concept, fact.period, fact.dimensions, fact.unit].append(fact)
    chosen = []
    for group in grouped.values():
        best = max(group, key=lambda f: f.decimals if f.decimals is not None else float("inf"))
        if all(f.value == best.value or (
                f.decimals is not None and best.decimals is not None and -30 <= f.decimals < best.decimals
                and abs(f.value - best.value) < 0.5 * 10 ** -f.decimals) for f in group):
            chosen.append(best)
        else:
            chosen.extend(group)
    return chosen


def member_sums(facts: Sequence[InstanceFact], arcs: Sequence[CalculationArc]) -> dict[tuple[str, date], MemberSum]:
    parts = defaultdict(set)
    totals = defaultdict(set)
    for fact in chain((f for f in facts if not f.dimensions), precise_members(facts)):
        if fact.unit != "USD":
            continue
        if not fact.dimensions:
            totals[fact.concept, fact.period].add(fact.value)
        elif fact.concept in MEMBER_RULES and len(fact.dimensions) == 1:
            axis, member = fact.dimensions[0]
            if axis == MEMBER_RULES[fact.concept][0]:
                parts[fact.concept, fact.period].add((member, fact.value))

    found = defaultdict(list)
    for (concept, period), rows in parts.items():
        parent = MEMBER_RULES[concept][1]
        if (period.is_instant if parent == "us-gaap:Assets" else is_annual(period)) and (
                (concept, period) not in totals and len(dict(rows)) == len(rows)):
            amount = sum(value for _, value in rows)
            if isfinite(amount) and _reconciles(concept, amount, parent, period, totals, arcs):
                found[concept, period.end].append(MemberSum(amount, tuple(sorted(dict(rows))), parent))
    return {key: items[0] for key, items in found.items() if len(items) == 1}


def _reconciles(concept: str, amount: float, parent: str, period: Period,
                totals: dict, arcs: Sequence[CalculationArc]) -> bool:
    children = [arc for arc in arcs if arc.parent == parent]
    if not any(arc.child == concept and abs(arc.weight) == 1 for arc in children):
        return False
    if len({arc.child for arc in children}) != len(children):
        return False
    expected = totals.get((parent, period), set())
    if len(expected) != 1:
        return False
    total = 0.0
    for arc in children:
        values = {amount} if arc.child == concept else totals.get((arc.child, period), set())
        if len(values) != 1:
            return False
        total += arc.weight * next(iter(values))
    return abs(total - next(iter(expected))) < 0.5

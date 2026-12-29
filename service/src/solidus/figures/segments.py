from collections.abc import Mapping, Sequence

from solidus.figures.dimensional import MEMBER_RULES, precise_facts
from solidus.figures.revenue_structure import axis_name, BREAKDOWN_AXES
from solidus.kernel.facade import InstanceFact, REGISTRY, SegmentFigure

MEMBER_SUFFIX = " [Member]"


def _is_segment_marker(axis: str, member: str) -> bool:
    return axis_name(axis) == "ConsolidationItemsAxis" and member in (
        "us-gaap:OperatingSegmentsMember", "srt:OperatingSegmentsMember")


def _is_segment_fact(fact: InstanceFact) -> bool:
    if (fact.concept in MEMBER_RULES and len(fact.dimensions) == 1
            and fact.dimensions[0][0] == MEMBER_RULES[fact.concept][0]):
        return fact.unit == "USD"
    return (
        not fact.period.is_instant
        and fact.unit == "USD"
        and bool(fact.dimensions)
        and (fact.concept in REGISTRY["revenue"].defaults or any(
            axis_name(axis) in BREAKDOWN_AXES.values() or axis == "srt:MajorCustomersAxis"
            for axis, _ in fact.dimensions))
    )


def segment_figures(facts: Sequence[InstanceFact], labels: Mapping[str, str]) -> list[SegmentFigure]:
    figures = {}
    for fact in precise_facts(f for f in facts if _is_segment_fact(f)):
        dimensions = tuple(sorted(
            (axis, member, labels.get(member, member).removesuffix(MEMBER_SUFFIX))
            for axis, member in fact.dimensions
            if not _is_segment_marker(axis, member)
        ))
        key = (fact.concept, dimensions, fact.period, fact.value)
        figures.setdefault(key, SegmentFigure(
            fact.concept, labels.get(fact.concept, fact.concept), dimensions, fact.period, fact.value))
    return sorted(figures.values(), key=lambda f: (f.concept, f.period.end, f.dimensions))

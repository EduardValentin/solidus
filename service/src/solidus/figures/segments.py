from collections.abc import Mapping, Sequence
from itertools import chain

from solidus.figures.dimensional import MEMBER_RULES, precise_members
from solidus.kernel.facade import InstanceFact, SegmentFigure

SEGMENT_AXES = (
    "us-gaap:StatementBusinessSegmentsAxis",
    "srt:StatementGeographicalAxis",
    "srt:ProductOrServiceAxis",
    "srt:MajorCustomersAxis",
    "us-gaap:ContractWithCustomerSalesChannelAxis",
)
MEMBER_SUFFIX = " [Member]"


def _local(name: str) -> str:
    return name.rpartition(":")[2]


def _is_segment_marker(axis: str, member: str) -> bool:
    return _local(axis) == "ConsolidationItemsAxis" and _local(member) == "OperatingSegmentsMember"


def _is_segment_fact(fact: InstanceFact) -> bool:
    if (fact.concept in MEMBER_RULES and len(fact.dimensions) == 1
            and fact.dimensions[0][0] == MEMBER_RULES[fact.concept][0]):
        return fact.unit == "USD"
    return (
        not fact.period.is_instant
        and fact.unit == "USD"
        and any(axis in SEGMENT_AXES for axis, _ in fact.dimensions)
    )


def segment_figures(facts: Sequence[InstanceFact], labels: Mapping[str, str]) -> list[SegmentFigure]:
    figures = {}
    for fact in chain(precise_members(facts), facts):
        if not _is_segment_fact(fact):
            continue
        dimensions = tuple(sorted(
            (axis, member, labels.get(member, member).removesuffix(MEMBER_SUFFIX))
            for axis, member in fact.dimensions
            if not _is_segment_marker(axis, member)
        ))
        key = (fact.concept, dimensions, fact.period)
        figures.setdefault(key, SegmentFigure(
            fact.concept, labels.get(fact.concept, fact.concept), dimensions, fact.period, fact.value))
    return sorted(figures.values(), key=lambda f: (f.concept, f.period.end, f.dimensions))

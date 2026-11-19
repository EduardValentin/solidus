from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from research_data.domain.records import InstanceFact, Period

SEGMENT_AXES = (
    "us-gaap:StatementBusinessSegmentsAxis",
    "srt:StatementGeographicalAxis",
    "srt:ProductOrServiceAxis",
    "srt:MajorCustomersAxis",
)
MEMBER_SUFFIX = " [Member]"


@dataclass(frozen=True)
class SegmentFigure:
    concept: str
    concept_label: str
    dimensions: tuple[tuple[str, str, str], ...]
    period: Period
    value: float

    @property
    def member_labels(self) -> tuple[str, ...]:
        return tuple(label for _, _, label in self.dimensions)


def _local(name: str) -> str:
    return name.rpartition(":")[2]


def _is_segment_marker(axis: str, member: str) -> bool:
    return _local(axis) == "ConsolidationItemsAxis" and _local(member) == "OperatingSegmentsMember"


def _is_segment_fact(fact: InstanceFact) -> bool:
    return (
        not fact.period.is_instant
        and fact.unit == "USD"
        and any(axis in SEGMENT_AXES for axis, _ in fact.dimensions)
    )


def segment_figures(facts: Sequence[InstanceFact], labels: Mapping[str, str]) -> list[SegmentFigure]:
    figures = {}
    for fact in facts:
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

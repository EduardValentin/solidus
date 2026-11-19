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
    axis: str
    member: str
    member_label: str
    period: Period
    value: float


def segment_figures(facts: Sequence[InstanceFact], labels: Mapping[str, str]) -> list[SegmentFigure]:
    figures = []
    for fact in facts:
        if len(fact.dimensions) != 1 or fact.dimensions[0][0] not in SEGMENT_AXES:
            continue
        axis, member = fact.dimensions[0]
        label = labels.get(member, member).removesuffix(MEMBER_SUFFIX)
        figures.append(SegmentFigure(fact.concept, axis, member, label, fact.period, fact.value))
    return figures

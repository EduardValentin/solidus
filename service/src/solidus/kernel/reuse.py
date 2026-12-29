import re
from dataclasses import dataclass, replace

from solidus.kernel.line_items import REGISTRY
from solidus.kernel.records import Breakdown, BREAKDOWN_NAMES, MappingExample

STANDARD_CONCEPT = re.compile(r"(?:us-gaap|srt|dei):[A-Za-z][A-Za-z0-9]*")
STANDARD_MEMBER = re.compile(r"(?:us-gaap|srt|country):[A-Za-z][A-Za-z0-9]*")


def standard_concept(tag: str) -> bool:
    return bool(STANDARD_CONCEPT.fullmatch(tag))


def reusable_mapping(example: MappingExample) -> bool:
    item = REGISTRY.get(example.line_item)
    return bool(item and item.example_label and item.unit == example.unit
                and standard_concept(example.concept)
                and re.fullmatch(item.example_label, " ".join(example.label.split()), re.I))


@dataclass(frozen=True)
class BreakdownExample:
    name: str
    members: frozenset[tuple[str, ...]]

    @property
    def reusable(self) -> bool:
        return (self.name in BREAKDOWN_NAMES and len(self.members) >= 2
                and all(tags and all(STANDARD_MEMBER.fullmatch(tag) for tag in tags) for tags in self.members))

    @classmethod
    def from_breakdown(cls, breakdown: Breakdown) -> "BreakdownExample | None":
        if breakdown.company_only or breakdown.line_item != "revenue":
            return None
        members = frozenset(tuple(sorted(m.tags)) for m in breakdown.members)
        example = cls(breakdown.name, members)
        return example if example.reusable and len(members) == len(breakdown.members) else None


def scope_breakdown(breakdown: Breakdown, *, company_only: bool) -> Breakdown:
    offered = replace(breakdown, company_only=company_only)
    if not company_only and BreakdownExample.from_breakdown(offered):
        return offered
    return replace(breakdown, company_only=True)

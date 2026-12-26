"""The measures of a research run: arithmetic over the run and research answers of the service."""
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

SectionResult = Literal["at_once", "after_one_fix", "after_two_fixes", "reported", "missing"]
REVIEW_RULES = ("clarity", "completeness", "missing", "service", "source")
MEASURED_QUARTERS = 8
_FINDING = re.compile(r"(?P<key>[^:]+): *\d+: *(?P<rule>[^:]+): *.", re.DOTALL)


@dataclass(frozen=True)
class ReviewKey:
    subject: str
    round: int
    reviewer: str


@dataclass(frozen=True)
class ReviewFinding:
    round: int
    reviewer: str
    key: str | None
    rule: str


def review_key(step_key: str) -> ReviewKey | None:
    """A step key `review.<subject>.<round>.<reviewer>`, read from the right because a subject may hold a dot."""
    parts = step_key.rsplit(".", 2)
    if len(parts) != 3 or not parts[0].startswith("review.") or not parts[1].isdigit():
        return None
    return ReviewKey(parts[0].removeprefix("review."), int(parts[1]), parts[2])


def review_findings(steps: Sequence[Mapping]) -> list[ReviewFinding]:
    found = []
    for step in steps:
        review = review_key(step["key"])
        if review is None:
            continue
        for line in step["findings"]:
            read = _FINDING.match(line)
            key = read["key"].strip() if read else None
            rule = read["rule"].strip() if read else "other"
            found.append(ReviewFinding(review.round, review.reviewer, key,
                                       rule if rule in REVIEW_RULES else "other"))
    return found


def section_results(items: Sequence[Mapping], findings: Sequence[ReviewFinding]) -> dict[str, SectionResult]:
    return {key: _section_result(item["state"], [found.round for found in findings if found.key == key])
            for key, item in _measured_sections(items).items()}


def _section_result(state: str, rounds: list[int]) -> SectionResult:
    if state == "missing":
        return "missing"
    last_round = max(rounds, default=None)
    if state == "has_findings" or last_round == 2:
        return "reported"
    return {None: "at_once", 0: "after_one_fix", 1: "after_two_fixes"}[last_round]


def _measured_sections(items: Sequence[Mapping]) -> dict[str, Mapping]:
    """The sections a research run writes: all but the verdict, and of the calls the newest quarters."""
    sections = {item["item"].removeprefix("section:"): item for item in items if item["kind"] == "section"}
    sections.pop("verdict", None)
    older_calls = sorted(key for key in sections if key.startswith("calls/"))[:-MEASURED_QUARTERS]
    return {key: item for key, item in sections.items() if key not in older_calls}

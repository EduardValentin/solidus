"""The measures of a research run: arithmetic over the run and research answers of the service."""
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

REVIEW_RULES = ("clarity", "completeness", "missing", "service", "source")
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

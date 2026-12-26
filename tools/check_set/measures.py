"""The measures of a research run: arithmetic over the run and research answers of the service."""
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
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


def findings_by_rule(findings: Sequence[ReviewFinding]) -> dict[str, int]:
    return _counted(found.rule for found in findings)


def stored_findings_by_rule(items: Sequence[Mapping]) -> dict[str, int]:
    measured = [*_measured_sections(items).values(), *_standard_judgments(items).values()]
    return _counted(found["rule"] for item in measured for found in item["findings"])


def judgment_levels(items: Sequence[Mapping]) -> dict[str, str]:
    return {target: item["level"] or "missing" for target, item in _standard_judgments(items).items()}


def company_result(run: Mapping, research: Mapping, peers: Sequence[str]) -> dict:
    """One company of a result file, from `GET /api/runs/{id}` and every item of `GET .../research`."""
    findings = review_findings(run["steps"])
    return {
        "peers": list(peers),
        "run_id": run["id"],
        "status": run["status"],
        "error": run["error"],
        "duration_seconds": _seconds(run["started_at"], run["finished_at"]),
        "usage": run["usage"],
        "estimated_usd": run["estimated_usd"],
        "sections": section_results(research["items"], findings),
        "review_findings_by_rule": findings_by_rule(findings),
        "stored_findings_by_rule": stored_findings_by_rule(research["items"]),
        "judgments": judgment_levels(research["items"]),
    }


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


def _standard_judgments(items: Sequence[Mapping]) -> dict[str, Mapping]:
    judgments = {item["item"].removeprefix("judgment:"): item for item in items if item["kind"] == "judgment"}
    return {target: item for target, item in judgments.items() if target.startswith("statement:")}


def _counted(rules: Iterable[str]) -> dict[str, int]:
    return dict(sorted(Counter(rules).items()))


def _seconds(started_at: str | None, finished_at: str | None) -> int | None:
    if started_at is None or finished_at is None:
        return None
    return round((datetime.fromisoformat(finished_at) - datetime.fromisoformat(started_at)).total_seconds())

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from solidus.run_plans.ports.facade import AgentStep, Step, StepResult

MAX_FIXES = 2
ReviewState = Literal["working", "passed", "reported"]


@dataclass(frozen=True)
class Review:
    """One text: the agent that writes and fixes it, and the agents that review it, together, in every round."""

    subject: str
    writer: str
    write_input: str
    reviewers: tuple[str, ...]
    review_input: str
    after: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Standing:
    state: ReviewState
    steps: tuple[Step, ...] = ()
    findings: tuple[str, ...] = ()


def review_steps(review: Review, done: Mapping[str, StepResult]) -> list[Step]:
    """What comes next: the text, a round of reviews or a fix; nothing once the review has ended."""
    return list(_standing(review, done).steps)


def review_state(review: Review, done: Mapping[str, StepResult]) -> ReviewState:
    return _standing(review, done).state


def open_findings(review: Review, done: Mapping[str, StepResult]) -> tuple[str, ...]:
    """The findings left after the last fix, each as `<reviewer>: <finding>`."""
    return _standing(review, done).findings


def _standing(review: Review, done: Mapping[str, StepResult]) -> _Standing:
    written = f"write.{review.subject}"
    if written not in done:
        return _Standing("working", (AgentStep(written, review.writer, review.write_input, review.after),))
    for number in range(MAX_FIXES + 1):
        reviews = {f"review.{review.subject}.{number}.{reviewer}": reviewer for reviewer in review.reviewers}
        missing = tuple(AgentStep(key, reviewer, review.review_input, (written,), must_report=True)
                        for key, reviewer in reviews.items() if key not in done)
        if missing:
            return _Standing("working", missing)
        findings = tuple(f"{reviewer}: {finding}" for key, reviewer in reviews.items()
                         for finding in done[key].findings)
        if not findings:
            return _Standing("passed")
        if number == MAX_FIXES:
            break
        fix = AgentStep(f"fix.{review.subject}.{number + 1}", review.writer, "\n".join(findings), tuple(reviews),
                        conversation=_conversation(done[written]))
        if fix.key not in done:
            return _Standing("working", (fix,))
        written = fix.key
    return _Standing("reported", findings=findings)


def _conversation(written: StepResult) -> str | None:
    return None if written.result is None else written.result.conversation

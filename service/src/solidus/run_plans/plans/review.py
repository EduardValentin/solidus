from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from solidus.run_plans.ports.facade import AgentStep, Step, StepResult

MAX_FIXES = 2
# Its findings are sent to the writer and counted, and never hold a text back; it does not read the last fix
ADVISER = "prose-reviewer"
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
    """The findings left after the last fix, each as `<reviewer>: <finding>`, the adviser's apart."""
    return _standing(review, done).findings


def open_points(review: Review, done: Mapping[str, StepResult]) -> tuple[str, ...]:
    """What the adviser's last review found, as it wrote it."""
    for number in reversed(range(MAX_FIXES + 1)):
        step = done.get(_review_key(review, number, ADVISER))
        if step is not None:
            return step.findings
    return ()


def writer_conversation(review: Review, done: Mapping[str, StepResult]) -> str | None:
    """The conversation of the writer's last step, so the next one remembers what it wrote."""
    keys = [f"fix.{review.subject}.{number}" for number in range(MAX_FIXES, 0, -1)]
    return next((_conversation(done[key]) for key in (*keys, f"write.{review.subject}") if key in done), None)


def _standing(review: Review, done: Mapping[str, StepResult]) -> _Standing:
    written = f"write.{review.subject}"
    if written not in done:
        return _Standing("working", (AgentStep(written, review.writer, review.write_input, review.after),))
    for number in range(MAX_FIXES + 1):
        reviewers = [each for each in review.reviewers if number < MAX_FIXES or each != ADVISER]
        reviews = {_review_key(review, number, reviewer): reviewer for reviewer in reviewers}
        missing = tuple(_review_step(review, number, reviewer, done, written)
                        for key, reviewer in reviews.items() if key not in done)
        if missing:
            return _Standing("working", missing)
        findings = {reviewer: tuple(f"{reviewer}: {finding}" for finding in done[key].findings)
                    for key, reviewer in reviews.items()}
        every = tuple(finding for found in findings.values() for finding in found)
        if not every:
            return _Standing("passed")
        if number == MAX_FIXES:
            blocking = tuple(finding for reviewer, found in findings.items() if reviewer != ADVISER
                             for finding in found)
            return _Standing("reported", findings=blocking) if blocking else _Standing("passed")
        fix = AgentStep(f"fix.{review.subject}.{number + 1}", review.writer, "\n".join(every), tuple(reviews),
                        conversation=_conversation(done[written]))
        if fix.key not in done:
            return _Standing("working", (fix,))
        written = fix.key


def _review_key(review: Review, number: int, reviewer: str) -> str:
    return f"review.{review.subject}.{number}.{reviewer}"


def _review_step(review: Review, number: int, reviewer: str, done: Mapping[str, StepResult],
                 written: str) -> AgentStep:
    """On a later look the adviser is handed what it found first, in the conversation where it found it."""
    text, conversation = review.review_input, None
    if reviewer == ADVISER and number > 0:
        first = done[_review_key(review, 0, ADVISER)]
        text = "\n".join([text, "Earlier points:", *(first.findings or ("none",))])
        conversation = _conversation(first)
    return AgentStep(_review_key(review, number, reviewer), reviewer, text, (written,), must_report=True,
                     conversation=conversation)


def _conversation(written: StepResult) -> str | None:
    return None if written.result is None else written.result.conversation

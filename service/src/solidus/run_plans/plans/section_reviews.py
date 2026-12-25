from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from solidus.run_plans.plans.review import open_findings, Review, review_state
from solidus.run_plans.ports.facade import ServiceStep, StepResult

REVIEWERS = ("prose-reviewer", "fact-checker")

# (company, the subject's keys, the open findings) -> the keys withheld, joined by ", "
Withhold = Callable[[str, Sequence[str], Sequence[str]], str]


@dataclass(frozen=True)
class Subject:
    """What one writer step writes: the research sections under `keys`."""

    name: str
    writer: str
    keys: tuple[str, ...]


def section_review(company: str, subject: Subject, panels: Sequence[tuple[int, str]] = ()) -> Review:
    """`panels` holds the id and title of each panel the writer may refer to."""
    sections = f"Sections: {', '.join(subject.keys)}"
    write_lines = [f"Company: {company}", "Task: write", sections]
    if panels:
        write_lines.append(f"Panels: {'; '.join(f'{panel} {title}' for panel, title in panels)}")
    return Review(subject.name, subject.writer, "\n".join(write_lines), REVIEWERS,
                  f"Company: {company}\nTask: review\n{sections}")


def withhold_step(company: str, subject: Subject, done: Mapping[str, StepResult],
                  withhold: Withhold) -> ServiceStep | None:
    """The step that withholds what the last review still names; None when there is nothing left to withhold."""
    review = section_review(company, subject)
    key = _withhold_key(subject)
    if key in done or review_state(review, done) != "reported":
        return None
    findings = open_findings(review, done)
    return ServiceStep(key, lambda: withhold(company, subject.keys, findings))


def settled(company: str, subject: Subject, done: Mapping[str, StepResult]) -> bool:
    state = review_state(section_review(company, subject), done)
    return state == "passed" or (state == "reported" and _withhold_key(subject) in done)


def withheld_keys(subject: Subject, done: Mapping[str, StepResult]) -> tuple[str, ...]:
    step = done.get(_withhold_key(subject))
    return tuple(step.text.split(", ")) if step and step.text else ()


def passed_keys(company: str, subject: Subject, done: Mapping[str, StepResult]) -> tuple[str, ...]:
    """The keys of a settled subject that are neither withheld nor reported as never saved."""
    if not settled(company, subject, done):
        return ()
    left_out = {*withheld_keys(subject, done), *_missing_keys(company, subject, done)}
    return tuple(key for key in subject.keys if key not in left_out)


def _missing_keys(company: str, subject: Subject, done: Mapping[str, StepResult]) -> set[str]:
    # An open finding reads `<reviewer>: <key>: <line>: <rule>: <text>`
    named = [finding.split(": ", 4) for finding in open_findings(section_review(company, subject), done)]
    return {parts[1] for parts in named if len(parts) > 3 and parts[3] == "missing"}


def _withhold_key(subject: Subject) -> str:
    return f"withhold.{subject.name}"

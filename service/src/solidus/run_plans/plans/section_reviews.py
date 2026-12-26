from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from solidus.run_plans.plans.review import (
    ADVISER,
    open_findings,
    open_points,
    Review,
    review_state,
    writer_conversation,
)
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step, StepResult

REVIEWERS = (ADVISER, "fact-checker")
CUT = ("Task: cut\n"
       "Delete the statement that each finding below names. But where a finding says only that a true statement names "
       "no source, and gives the source that shows it, keep the statement and add that source.\n"
       "Then repair only what depended on a deleted statement, so that what is left is true and reads as whole "
       "sentences: a pronoun or topic that lost its noun, a bold topic, a count or total of listed items, a link such "
       "as \"the middle\", an item that no longer says what it is about.\n"
       "Add no new fact, figure or other source, and change nothing else. This holds also where another of your rules "
       "says to keep a sentence. Save each named section with save_section.")

# (company, the subject's keys, the open findings) -> the keys withheld, joined by ", "
Withhold = Callable[[str, Sequence[str], Sequence[str]], str]
# (company, the subject's keys, the open findings, the open points) -> the keys still withheld, joined by ", "
Close = Callable[[str, Sequence[str], Sequence[str], Sequence[str]], str]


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


def end_step(company: str, subject: Subject, done: Mapping[str, StepResult], withhold: Withhold,
             close: Close) -> Step | None:
    """What a reviewed subject still needs: findings left after the last fix are withheld, then cut, and the
    service settles what stays withheld and keeps the open points. None when there is nothing left to do."""
    review = section_review(company, subject)
    state = review_state(review, done)
    if state == "working":
        return None
    findings, points = open_findings(review, done), open_points(review, done)
    withholding, cutting, closing = (f"{each}.{subject.name}" for each in ("withhold", "cut", "close"))
    if state == "reported" and withholding not in done:
        return ServiceStep(withholding, lambda: withhold(company, subject.keys, findings))
    if closing in done or (withholding not in done and not points):
        return None
    cuttable = _cuttable(findings)
    if cuttable and done[withholding].text and cutting not in done:
        text = "\n".join([f"Company: {company}", f"Sections: {', '.join(subject.keys)}", CUT, *cuttable])
        return AgentStep(cutting, subject.writer, text, (withholding,),
                         conversation=writer_conversation(review, done))
    return ServiceStep(closing, lambda: close(company, subject.keys, findings, points))


def settled(company: str, subject: Subject, done: Mapping[str, StepResult]) -> bool:
    return (review_state(section_review(company, subject), done) != "working"
            and end_step(company, subject, done, _not_run, _not_run) is None)


def withheld_keys(subject: Subject, done: Mapping[str, StepResult]) -> tuple[str, ...]:
    step = done.get(f"close.{subject.name}") or done.get(f"withhold.{subject.name}")
    return tuple(step.text.split(", ")) if step and step.text else ()


def cut_findings(company: str, subject: Subject, done: Mapping[str, StepResult]) -> list[str]:
    """The findings a cut answered, of the keys no longer withheld, without the reviewer's name."""
    if f"cut.{subject.name}" not in done:
        return []
    given = _cuttable(open_findings(section_review(company, subject), done))
    cut = {*done[f"withhold.{subject.name}"].text.split(", ")} - {*withheld_keys(subject, done)}
    return [finding.partition(": ")[2] for finding in given if _parts(finding)[1] in cut]


def passed_keys(company: str, subject: Subject, done: Mapping[str, StepResult]) -> tuple[str, ...]:
    """The keys of a settled subject that are neither withheld nor reported as never saved."""
    if not settled(company, subject, done):
        return ()
    left_out = {*withheld_keys(subject, done), *_missing_keys(company, subject, done)}
    return tuple(key for key in subject.keys if key not in left_out)


def point_count(company: str, subjects: Sequence[Subject], done: Mapping[str, StepResult]) -> int:
    return sum(len(open_points(section_review(company, subject), done))
               for subject in subjects if settled(company, subject, done))


def _missing_keys(company: str, subject: Subject, done: Mapping[str, StepResult]) -> set[str]:
    return {_parts(finding)[1] for finding in open_findings(section_review(company, subject), done)
            if _is_missing(finding)}


def _cuttable(findings: Sequence[str]) -> list[str]:
    return [finding for finding in findings if not _is_missing(finding)]


def _is_missing(finding: str) -> bool:
    parts = _parts(finding)
    return len(parts) > 3 and parts[3] == "missing"


def _parts(finding: str) -> list[str]:
    # An open finding reads `<reviewer>: <key>: <line>: <rule>: <text>`
    return finding.split(": ", 4)


def _not_run(*_: object) -> str:
    return ""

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
SENSE_READER = "coherence-reviewer"
CUT = ("Task: cut\n"
       "Delete the statement that each finding below names. But where a finding says only that a true statement names "
       "no source, and gives the source that shows it, keep the statement and add that source.\n"
       "Then repair only what depended on a deleted statement, so that what is left is true and reads as whole "
       "sentences: a pronoun or topic that lost its noun, a bold topic, a count or total of listed items, a link such "
       "as \"the middle\", an item that no longer says what it is about.\n"
       "Add no new fact, figure or other source, and change nothing else. This holds also where another of your rules "
       "says to keep a sentence. Save each named section with save_section.")
REPAIR = ("Task: repair\n"
          "A cut left the sentences below broken: each has lost what it rests on, or no longer matches what follows it.\n"
          "Change only what each line names, so that the section reads whole: name again what a pronoun or a \"the\" "
          "stands for, make a count match its list, or delete the sentence. If a sentence already reads whole, leave it "
          "as it is.\n"
          "Add no new fact, figure or source. Save each named section with save_section.")

# (company, the keys, the findings, then True when their text is already cut) -> the keys withheld, joined by ", "
Withhold = Callable[..., str]
# (company, the subject's keys, the open findings, the open points, what is still broken)
# -> the keys still withheld, joined by ", "
Close = Callable[..., str]


@dataclass(frozen=True)
class Subject:
    """What one writer step writes: the research sections under `keys`."""

    name: str
    writer: str
    keys: tuple[str, ...]


@dataclass(frozen=True)
class Standing:
    passed: tuple[str, ...]
    # stored as passed, though the run's reviews of them never ended
    unreviewed: tuple[str, ...]
    withheld: tuple[str, ...]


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
    """What a reviewed subject still needs: findings left after the last fix are withheld, then cut, what was cut
    is read for sense, and the service settles what stays withheld and keeps the open points. None when there is
    nothing left to do."""
    review = section_review(company, subject)
    state = review_state(review, done)
    if state == "working":
        return None
    findings, points = open_findings(review, done), open_points(review, done)
    withholding, cutting, closing = (f"{each}.{subject.name}" for each in ("withhold", "cut", "close"))
    if state == "reported" and withholding not in done:
        return ServiceStep(withholding, lambda: withhold(company, subject.keys, findings))
    if cutting in done:
        return _after_the_cut(company, subject, done, withhold, close)
    if closing in done or (withholding not in done and not points):
        return None
    cuttable = _cuttable(findings)
    if cuttable and done[withholding].text:
        text = "\n".join([f"Company: {company}", f"Sections: {', '.join(subject.keys)}", CUT, *cuttable])
        return AgentStep(cutting, subject.writer, text, (withholding,),
                         conversation=writer_conversation(review, done))
    return ServiceStep(closing, lambda: close(company, subject.keys, findings, points))


def _after_the_cut(company: str, subject: Subject, done: Mapping[str, StepResult], withhold: Withhold,
                   close: Close) -> Step | None:
    """What was cut is read, repaired once by its writer where it no longer makes sense, and read again."""
    review = section_review(company, subject)
    first, hold, repair, second, settling = (f"{each}.{subject.name}{number}" for each, number in (
        ("check", ".0"), ("hold", ""), ("repair", ""), ("check", ".1"), ("settle", "")))
    if settling in done:
        return None
    cut = done[f"withhold.{subject.name}"].text.split(", ")
    read = "\n".join([f"Company: {company}", "Task: check", f"Sections: {', '.join(cut)}"])
    if first not in done:
        return AgentStep(first, SENSE_READER, read, (f"cut.{subject.name}",), must_report=True)
    broken = _of_the_sections(done[first].findings, cut)
    if broken:
        if hold not in done:
            return ServiceStep(hold, lambda: withhold(company, cut, broken, True))
        if repair not in done:
            text = "\n".join([f"Company: {company}", f"Sections: {', '.join(cut)}", REPAIR, *broken])
            conversation = _conversation(done[f"cut.{subject.name}"]) or writer_conversation(review, done)
            return AgentStep(repair, subject.writer, text, (hold,), conversation=conversation)
        if second not in done:
            return AgentStep(second, SENSE_READER, "\n".join([read, "Earlier points:", *broken]), (repair,),
                             must_report=True, conversation=_conversation(done[first]))
        broken = _of_the_sections(done[second].findings, cut)
    findings, points = open_findings(review, done), open_points(review, done)
    return ServiceStep(settling, lambda: close(company, subject.keys, findings, points, broken))


def _of_the_sections(findings: Sequence[str], keys: Sequence[str]) -> tuple[str, ...]:
    # A finding reads `<key>: <line>: broken: <text>`; one of a section that was not asked for is dropped
    return tuple(finding for finding in findings if finding.partition(": ")[0] in keys)


def _conversation(step: StepResult) -> str | None:
    return None if step.result is None else step.result.conversation


def settled(company: str, subject: Subject, done: Mapping[str, StepResult]) -> bool:
    return (review_state(section_review(company, subject), done) != "working"
            and end_step(company, subject, done, _not_run, _not_run) is None)


def withheld_keys(subject: Subject, done: Mapping[str, StepResult]) -> tuple[str, ...]:
    step = next((done[key] for key in (f"{each}.{subject.name}" for each in ("settle", "close", "withhold"))
                 if key in done), None)
    return tuple(step.text.split(", ")) if step and step.text else ()


def cut_findings(company: str, subject: Subject, done: Mapping[str, StepResult]) -> list[str]:
    """The findings a cut answered, of the keys no longer withheld, without the reviewer's name."""
    if f"cut.{subject.name}" not in done:
        return []
    given = _cuttable(open_findings(section_review(company, subject), done))
    cut = {*done[f"withhold.{subject.name}"].text.split(", ")} - {*withheld_keys(subject, done)}
    return [finding.partition(": ")[2] for finding in given if _parts(finding)[1] in cut]


def standing_of(company: str, subjects: Sequence[Subject], done: Mapping[str, StepResult],
                states: Mapping[str, str]) -> Standing:
    """The sections this run wrote, by what is stored of them now; `states` holds each saved key's status."""
    written = [(key, settled(company, subject, done), states.get(key))
               for subject in subjects if f"write.{subject.name}" in done for key in subject.keys]
    return Standing(
        tuple(key for key, through, state in written if through and state == "passed"),
        tuple(key for key, through, state in written if not through and state == "passed"),
        tuple(key for key, _, state in written if state == "has_findings"))


def point_count(company: str, subjects: Sequence[Subject], done: Mapping[str, StepResult]) -> int:
    return sum(len(open_points(section_review(company, subject), done))
               for subject in subjects if settled(company, subject, done))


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

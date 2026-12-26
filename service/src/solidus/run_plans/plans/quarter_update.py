from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.plans.judgment import judge_step
from solidus.run_plans.plans.read_kpis import BY_RULE, ReadKpisPlan, WaitingKpi
from solidus.run_plans.plans.research import (
    CALL_TRENDS,
    call_subject,
    JUDGED_AFTER_THE_TRENDS,
    review_lines,
    subject_steps,
    unreviewed_lines,
)
from solidus.run_plans.plans.section_reviews import (
    Close,
    settled,
    standing_of,
    Subject,
    Withhold,
)
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step, StepResult

REFRESH = "refresh"
(CALL_TRENDS_KEY,) = CALL_TRENDS.keys
GUIDANCE = f"statement:{JUDGED_AFTER_THE_TRENDS}"
SECTION_LINE, JUDGMENT_LINE = "section ", "judgment "
NOT_LISTS = "request.sections and request.judgments must be lists of text"
KPIS_NOT_A_CHOICE = "request.kpis must be true or false"


@dataclass(frozen=True)
class QuarterWork:
    """What the service does for a quarter update; each function takes the company's ticker first."""

    # what the preview offers, read through its attributes; None when the company is not loaded
    selectable: Callable[[str], object | None]
    refresh: Callable[[str], str]
    read_kpis_by_rule: Callable[[str], str]
    kpis_waiting: Callable[[str], Sequence[WaitingKpi]]
    withhold: Withhold
    close: Close
    # the status stored for each saved section, by key
    states: Callable[[str], Mapping[str, str]]
    # id and title of every panel on the page that is not hidden
    panels: Callable[[str], Sequence[tuple[int, str]]]


class QuarterUpdatePlan(PlanDefaults):
    """The kind of run that renews what a new quarter made old, once the company is refreshed.

    A saved item is no longer selectable, so the selection is fixed once, in the text of the `refresh` step."""

    kind = "quarter_update"
    default_budget_usd = 5.0

    def __init__(self, work: QuarterWork) -> None:
        self._work = work
        self._read_kpis = ReadKpisPlan(work.read_kpis_by_rule, work.kpis_waiting)

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        sections, judgments = request.get("sections"), request.get("judgments")
        reasons = []
        if not (_is_choice(sections) and _is_choice(judgments)):
            reasons.append(NOT_LISTS)
        if not isinstance(request.get("kpis"), bool | None):
            reasons.append(KPIS_NOT_A_CHOICE)
        found = self._work.selectable(company)
        if found is None:
            return reasons
        if not found.offered:
            return [*reasons, found.reason]
        if _is_choice(sections):
            reasons += _section_refusals(sections or (), found)
        if _is_choice(judgments):
            reasons += _unknown("judgments", judgments or (), "renew", found.judgments, "no judgment")
        return reasons

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if REFRESH not in done:
            return [ServiceStep(REFRESH, lambda: self._refresh(request))]
        return [
            *self._kpi_steps(request, done),
            *self._section_steps(request["company"], done),
            *_judge_steps(request["company"], done),
        ]

    def result(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> str:
        company = request["company"]
        subjects = _subjects(done)
        standing = standing_of(company, subjects, done, self._work.states(company))
        passed, withheld = standing.passed, standing.withheld
        found = self._work.selectable(company)
        renewed = [target for target in _selected(done, JUDGMENT_LINE)
                   if _renew_step(company, target).key in done and target not in found.judgments]
        left = [*_writable(found), *found.judgments]
        return "\n".join([
            self._read_kpis.result(request, done),
            f"sections passed: {', '.join(passed) or 'none'}",
            f"sections withheld: {', '.join(withheld) or 'none'}",
            *review_lines(company, subjects, done),
            *unreviewed_lines(standing),
            f"judgments renewed: {len(renewed)}",
            f"still needing renewal: {', '.join(left)}" if left else "nothing needs renewal",
        ])

    def _refresh(self, request: Mapping[str, object]) -> str:
        company = request["company"]
        collected = self._work.refresh(company)
        found = self._work.selectable(company)
        sections, judgments = request.get("sections"), request.get("judgments")
        if sections is None:
            sections = _writable(found)
        if judgments is None:
            judgments = found.judgments
        return "\n".join([
            collected,
            *(f"{SECTION_LINE}{key}" for key in dict.fromkeys(sections)),
            *(f"{JUDGMENT_LINE}{target}" for target in dict.fromkeys(judgments)),
        ])

    def _kpi_steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if BY_RULE in done and request.get("kpis") is False:
            return []
        return self._read_kpis.steps(request, done)

    def _section_steps(self, company: str, done: Mapping[str, StepResult]) -> list[Step]:
        subjects = _subjects(done)
        calls = [subject for subject in subjects if subject != CALL_TRENDS]
        ready = subjects if all(settled(company, call, done) for call in calls) else calls
        return subject_steps(company, ready, done, self._work.withhold, self._work.close,
                             self._work.panels(company))


def _selected(done: Mapping[str, StepResult], line_start: str) -> list[str]:
    lines = done[REFRESH].text.split("\n") if REFRESH in done else []
    return [line.removeprefix(line_start) for line in lines if line.startswith(line_start)]


def _subjects(done: Mapping[str, StepResult]) -> list[Subject]:
    return [CALL_TRENDS if key == CALL_TRENDS_KEY else call_subject(key) for key in _selected(done, SECTION_LINE)]


def _judge_steps(company: str, done: Mapping[str, StepResult]) -> list[Step]:
    trends_settled = CALL_TRENDS not in _subjects(done) or settled(company, CALL_TRENDS, done)
    steps = [_renew_step(company, target) for target in _selected(done, JUDGMENT_LINE)
             if target != GUIDANCE or trends_settled]
    return [step for step in steps if step.key not in done]


def _renew_step(company: str, target: str) -> AgentStep:
    return judge_step(company, target, "renew")


def _is_choice(value: object) -> bool:
    return value is None or isinstance(value, list) and all(isinstance(each, str) for each in value)


def _writable(found: object) -> list[str]:
    return [*([found.call_section] if found.call_section else []), *([CALL_TRENDS_KEY] if found.call_trends else [])]


def _section_refusals(sections: Sequence[str], found: object) -> list[str]:
    reasons = _unknown("sections", sections, "write", _writable(found), "no section")
    if CALL_TRENDS_KEY in sections and found.call_section and found.call_section not in sections:
        reasons.append(f"{CALL_TRENDS_KEY} needs {found.call_section}, which is not written; select it too")
    return reasons


def _unknown(field: str, named: Sequence[str], verb: str, allowed: Sequence[str], nothing: str) -> list[str]:
    return [f"request.{field} names {each}; this update can {verb} {', '.join(allowed) or nothing}"
            for each in dict.fromkeys(named) if each not in allowed]

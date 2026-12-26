from collections.abc import Callable, Mapping, Sequence

from solidus.kernel.facade import projection_refusals, VerdictInputs
from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.plans.review import (
    ADVISER,
    open_findings,
    open_points,
    Review,
    review_state,
    review_steps,
)
from solidus.run_plans.ports.facade import ServiceStep, Step, StepResult

ANALYST = "verdict-analyst"
REVIEWERS = (ADVISER, "fact-checker")
CONFIRM = "confirm"
SAVED = "verdict saved"


class VerdictPlan(PlanDefaults):
    """The analyst saves a verdict, which is reviewed and fixed, and the service confirms it is there and keeps the
    open points on it. Never cut."""

    kind = "verdict"
    default_budget_usd = 5.0

    def __init__(self, researched: Callable[[str], bool], inputs: Callable[[str], VerdictInputs | None],
                 saved: Callable[[str], bool], note_points: Callable[..., None]) -> None:
        self._researched = researched
        self._inputs = inputs
        self._saved = saved
        self._note_points = note_points

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        unresearched = [] if self._researched(company) else [f"{company} is not researched; run research first"]
        return unresearched + projection_refusals(company, self._inputs(company))

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if CONFIRM in done:
            return []
        company = request["company"]
        review = _review(company)
        if review_state(review, done) == "working":
            return review_steps(review, done)
        points = open_points(review, done)
        return [ServiceStep(CONFIRM, lambda: self._confirmed(company, points))]

    def result(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> str:
        review = _review(request["company"])
        if review_state(review, done) == "working":
            return SAVED
        findings, points = open_findings(review, done), open_points(review, done)
        return "\n".join([
            SAVED,
            *(["Findings left:", *findings] if findings else []),
            *([f"Open prose points: {len(points)}."] if points else []),
        ])

    def _confirmed(self, company: str, points: Sequence[str]) -> str:
        if not self._saved(company):
            raise ValueError("the verdict was not saved")
        self._note_points(company, points=points)
        return SAVED


def _review(company: str) -> Review:
    return Review(
        subject="verdict", writer=ANALYST, write_input=f"Company: {company}\nTask: write", reviewers=REVIEWERS,
        review_input=(f"Company: {company}\nTask: review\nSections: verdict\n"
                      "A sentence that states a judgment may use a judgment word."))

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime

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
    """The analyst saves a verdict, which is reviewed and fixed, and the service confirms this run saved it and keeps
    the open points on it. Never cut."""

    kind = "verdict"
    default_budget_usd = 5.0

    def __init__(self, researched: Callable[[str], bool], inputs: Callable[[str], VerdictInputs | None],
                 saved_at: Callable[[str], datetime | None], note_points: Callable[..., None]) -> None:
        self._researched = researched
        self._inputs = inputs
        self._saved_at = saved_at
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
        return [ServiceStep(CONFIRM, lambda: self._confirmed(company, request["run_created_at"], points))]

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

    def _confirmed(self, company: str, run_created_at: datetime, points: Sequence[str]) -> str:
        saved_at = self._saved_at(company)
        if saved_at is None or saved_at < run_created_at:
            raise ValueError("the verdict was not saved")
        self._note_points(company, points=points)
        return SAVED


def _review(company: str) -> Review:
    return Review(
        subject="verdict", writer=ANALYST, write_input=f"Company: {company}\nTask: write", reviewers=REVIEWERS,
        review_input=(f"Company: {company}\nTask: review\nSections: verdict\n"
                      "A sentence that states a judgment may use a judgment word."))

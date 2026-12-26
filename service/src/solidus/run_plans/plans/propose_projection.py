from collections.abc import Callable, Mapping
from datetime import datetime

from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step, StepResult

ANALYST = "projection-analyst"
PROPOSE, FIX, CONFIRM = "propose", "fix", "confirm"
PROPOSED = "projection proposed"
UNCHANGED = "projection unchanged: this run saved nothing"


class ProposeProjectionPlan(PlanDefaults):
    """The analyst proposes a projection, gets the problems the service finds in it once, and the service confirms it.

    `problems` answers as `proposal_problems` does."""

    kind = "propose_projection"
    default_budget_usd = 5.0

    def __init__(self, problems: Callable[[str], list[str]], researched: Callable[[str], bool],
                 changed_at: Callable[[str], datetime | None]) -> None:
        self._problems = problems
        self._researched = researched
        self._changed_at = changed_at

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        return [] if self._researched(company) else [f"{company} is not researched; run research first"]

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if CONFIRM in done:
            return []
        company = request["company"]
        if PROPOSE not in done:
            task = "propose" if self._changed_at(company) is None else "update"
            return [AgentStep(PROPOSE, ANALYST, f"Company: {company}\nTask: {task}"), self._confirm(request, PROPOSE)]
        if FIX in done:
            return [self._confirm(request, FIX)]
        problems = self._problems(company)
        if not problems:
            return [self._confirm(request, PROPOSE)]
        proposed = done[PROPOSE].result
        fix = AgentStep(FIX, ANALYST, "\n".join(["Task: fix", *problems]), (PROPOSE,),
                        conversation=None if proposed is None else proposed.conversation)
        return [fix, self._confirm(request, FIX)]

    def _confirm(self, request: Mapping[str, object], last: str) -> ServiceStep:
        return ServiceStep(CONFIRM, lambda: self._confirmed(request["company"], request["run_created_at"]), (last,))

    def _confirmed(self, company: str, run_created_at: datetime) -> str:
        problems = self._problems(company)
        if problems:
            raise ValueError("; ".join(problems))
        return PROPOSED if self._changed_at(company) >= run_created_at else UNCHANGED

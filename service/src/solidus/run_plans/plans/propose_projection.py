from collections.abc import Callable, Mapping

from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step, StepResult

ANALYST = "projection-analyst"
PROPOSE, FIX, CONFIRM = "propose", "fix", "confirm"
PROPOSED = "projection proposed"


class ProposeProjectionPlan(PlanDefaults):
    """The analyst proposes a projection, gets the problems the service finds in it once, and the service confirms it.

    `problems` answers as `proposal_problems` does."""

    kind = "propose_projection"
    default_budget_usd = 5.0

    def __init__(self, problems: Callable[[str], list[str]], researched: Callable[[str], bool],
                 has_projection: Callable[[str], bool]) -> None:
        self._problems = problems
        self._researched = researched
        self._has_projection = has_projection

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        return [] if self._researched(company) else [f"{company} is not researched; run research first"]

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if CONFIRM in done:
            return []
        company = request["company"]
        if PROPOSE not in done:
            task = "update" if self._has_projection(company) else "propose"
            return [AgentStep(PROPOSE, ANALYST, f"Company: {company}\nTask: {task}"), self._confirm(company, PROPOSE)]
        if FIX in done:
            return [self._confirm(company, FIX)]
        problems = self._problems(company)
        if not problems:
            return [self._confirm(company, PROPOSE)]
        proposed = done[PROPOSE].result
        fix = AgentStep(FIX, ANALYST, "\n".join(["Task: fix", *problems]), (PROPOSE,),
                        conversation=None if proposed is None else proposed.conversation)
        return [fix, self._confirm(company, FIX)]

    def _confirm(self, company: str, last: str) -> ServiceStep:
        return ServiceStep(CONFIRM, lambda: self._confirmed(company), (last,))

    def _confirmed(self, company: str) -> str:
        problems = self._problems(company)
        if problems:
            raise ValueError("; ".join(problems))
        return PROPOSED

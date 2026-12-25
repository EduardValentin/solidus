import re
from collections.abc import Callable, Mapping
from typing import Literal

from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.ports.facade import AgentStep, Step, StepResult

JUDGE = "judgment-analyst"
TARGET_REQUIRED = "request.target is required; write statement:<key>, line:<source>:<name>, panel:<id> or kpi:<name>"
_NOT_IN_A_KEY = re.compile(r"[^A-Za-z0-9_-]")


class JudgmentPlan(PlanDefaults):
    """The kind of run that writes the one judgment `request.target` names."""

    kind = "judgment"
    default_budget_usd = 2.0

    def __init__(self, target_refusals: Callable[[str, str], list[str]]) -> None:
        self._target_refusals = target_refusals

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        target = request.get("target")
        if not isinstance(target, str) or not target:
            return [TARGET_REQUIRED]
        return self._target_refusals(company, target)

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        step = judge_step(request["company"], request["target"], "judge")
        return [] if step.key in done else [step]


def judge_step(company: str, target: str, task: Literal["judge", "renew"],
               after: tuple[str, ...] = ()) -> AgentStep:
    return AgentStep(f"judge.{_NOT_IN_A_KEY.sub('.', target)}", JUDGE,
                     f"Company: {company}\nTask: {task}\nTarget: {target}", after)

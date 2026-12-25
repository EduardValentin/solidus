from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from solidus.runs.ports.facade import AgentResult


@dataclass(frozen=True)
class AgentStep:
    """`key` holds letters, digits and . _ / - only; `label` is shown to the owner, the key when it is empty."""

    key: str
    agent: str
    input: str
    after: tuple[str, ...] = ()
    label: str = ""
    must_report: bool = False
    conversation: str | None = None


@dataclass(frozen=True)
class ServiceStep:
    """Work the service does itself. What `action` returns is the step's text."""

    key: str
    action: Callable[[], str | None]
    after: tuple[str, ...] = ()
    label: str = ""


Step = AgentStep | ServiceStep


@dataclass(frozen=True)
class StepResult:
    """`result` is None for a service step."""

    text: str
    findings: tuple[str, ...]
    result: AgentResult | None


class RunPlan(Protocol):
    kind: str
    default_budget_usd: float

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]: ...

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> Sequence[Step]:
        """Every step not done yet. `request` holds the run's `company` too; `done` is in the order the steps ended.
        A step may wait for steps that are not done."""

    def result(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> str: ...


class PlanDefaults:
    """A plan that refuses no request, and whose result is the text of the step done last."""

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        return []

    def result(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> str:
        return [step.text for step in done.values()][-1]

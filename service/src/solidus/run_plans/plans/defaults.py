from collections.abc import Mapping

from solidus.run_plans.ports.facade import StepResult


class PlanDefaults:
    """A plan that refuses no request, and whose result is the text of the step done last."""

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        return []

    def result(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> str:
        return [step.text for step in done.values()][-1]

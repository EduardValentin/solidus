from collections.abc import Mapping

from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.ports.facade import AgentStep, Step, StepResult
from solidus.runs.ports.facade import AgentDefinitions, BadAgentDefinition

STEP = "agent"


class SingleAgentPlan(PlanDefaults):
    """The kind of run in which one named agent works on one input."""

    kind = "single_agent"
    default_budget_usd = 2.0

    def __init__(self, definitions: AgentDefinitions) -> None:
        self._definitions = definitions

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]:
        reasons = self._agent_refusals(request.get("agent"))
        instruction = request.get("input")
        if not isinstance(instruction, str) or not instruction.strip():
            reasons.append("request.input must be text that says what the agent is to do")
        if not isinstance(request.get("conversation"), str | None):
            reasons.append("request.conversation must be the conversation of an earlier run, or left out")
        resume_input = request.get("resume_input")
        if resume_input is not None and (not isinstance(resume_input, str) or not resume_input.strip()
                                         or not request.get("conversation")):
            reasons.append("request.resume_input needs nonempty text and a conversation")
        return reasons

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if STEP in done:
            return []
        return [AgentStep(STEP, request["agent"], request["input"], conversation=request.get("conversation"),
                          resume_input=request.get("resume_input"))]

    def _agent_refusals(self, agent: object) -> list[str]:
        names = self._definitions.names()
        if agent not in names:
            return [f"request.agent {agent} is not an agent; use one of {', '.join(names)}"]
        try:
            self._definitions.get(agent)
        except BadAgentDefinition as refused:
            return list(refused.reasons)
        return []

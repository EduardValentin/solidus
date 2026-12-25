from fakes import FakeAgentDefinitions
from solidus.run_plans.engine.facade import AgentStep, StepResult
from solidus.run_plans.plans.facade import SingleAgentPlan
from solidus.runs.ports.facade import AgentDefinition

WRITER = AgentDefinition("writer", "Writes.", "You write.", (), "large", "high", True)
REQUEST = {"company": "ACME", "agent": "writer", "input": "Write."}
PLAN = SingleAgentPlan(FakeAgentDefinitions(WRITER))


def test_one_step_runs_the_named_agent():
    assert PLAN.steps(REQUEST, {}) == [AgentStep("agent", "writer", "Write.")]
    assert PLAN.steps(REQUEST, {"agent": StepResult("Done.", (), None)}) == []


def test_the_conversation_is_continued_and_kept():
    [step] = PLAN.steps({**REQUEST, "conversation": "conversation-1"}, {})

    assert step.conversation == "conversation-1"
    assert PLAN.result(REQUEST, {"agent": StepResult("Done.", (), None)}) == "Done."

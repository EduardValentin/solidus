from collections.abc import Callable
from dataclasses import asdict, dataclass

from solidus.run_plans.engine.engine_ports import EnginePorts
from solidus.runs.ports.facade import AgentEvent, AgentResult, AgentTask, ModelUsage, Run


@dataclass(frozen=True)
class TaskRequest:
    run: Run
    step: str
    agent: str
    input: str
    conversation: str | None
    budget_usd: float
    label: str
    resume_input: str | None = None


def run_agent_task(ports: EnginePorts, request: TaskRequest, cancelled: Callable[[], bool],
                   on_usage: Callable[[tuple[ModelUsage, ...], float], None]) -> AgentResult:
    """Runs one task and stores its events; `on_usage` gets the task's totals so far, and its final ones."""
    run_id, step = request.run.id, request.step
    definition = ports.definitions.get(request.agent)
    estimated_usd = 0.0

    def record(event: AgentEvent) -> None:
        nonlocal estimated_usd
        if event.kind == "usage":
            if event.estimated_usd is not None:
                estimated_usd = event.estimated_usd
            on_usage(event.usage, estimated_usd)
        ports.runs.add_event(run_id, step, event.kind, _payload(event))

    ports.runs.add_event(run_id, step, "step_started", {"agent": request.agent, "label": request.label})
    result = ports.runner.run(
        AgentTask(run_id, step, request.agent, definition.instructions, request.input, definition.tools,
                  definition.web_search, definition.tier, definition.effort, request.budget_usd,
                  request.conversation, request.resume_input),
        record, cancelled)
    on_usage(result.usage, result.estimated_usd)
    ports.runs.add_event(run_id, step, "step_finished", {
        "outcome": result.outcome, "error": result.error, "estimated_usd": result.estimated_usd})
    return result


def _payload(event: AgentEvent) -> dict:
    match event.kind:
        case "text":
            return {"text": event.text}
        case "tool_call":
            return {"tool": event.tool, "text": event.text}
        case "tool_result":
            return {"tool": event.tool, "text": event.text, "failed": event.failed}
        case "usage":
            return {"usage": [asdict(each) for each in event.usage], "estimated_usd": event.estimated_usd}

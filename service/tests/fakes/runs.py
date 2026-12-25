from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from itertools import count
from typing import get_args

from solidus.runs.ports.facade import (
    ACTIVE_STATUSES,
    CONTINUABLE_STATUSES,
    AgentDefinition,
    AgentEvent,
    AgentResult,
    AgentTask,
    ModelUsage,
    Outcome,
    Run,
    RunEvent,
    RunScopeOperations,
    RunStatus,
    RunStep,
    UnknownAgent,
    UnknownRun,
    UsageRow,
)


ANY_STATUS = get_args(RunStatus)


class InMemoryRunStore:
    def __init__(self) -> None:
        self._ids = count(1)
        self._runs: dict[int, Run] = {}
        self._events: dict[int, list[RunEvent]] = {}
        self._steps: dict[int, dict[str, RunStep]] = {}
        self._lock = threading.Lock()

    def create(self, kind: str, company: str, request: Mapping[str, object], budget_usd: float,
               started_by: int | None = None) -> Run:
        with self._lock:
            run = Run(next(self._ids), kind, company, deepcopy(dict(request)), "queued", None, None, None,
                      budget_usd, 0.0, (), False, None, datetime.now(UTC), None, None, started_by)
            self._runs[run.id] = run
            self._events[run.id] = []
            return run

    def attach_job(self, run_id: int, job_id: int) -> None:
        self._change(run_id, ANY_STATUS, job_id=job_id)

    def get(self, run_id: int) -> Run | None:
        return self._runs.get(run_id)

    def list(self, company: str | None, kind: str | None, active: bool, limit: int,
             offset: int) -> tuple[list[Run], int]:
        matching = [run for _, run in sorted(self._runs.items(), reverse=True)
                    if company in (None, run.company) and kind in (None, run.kind)
                    and (not active or run.status in ACTIVE_STATUSES)]
        page = matching[offset:offset + limit]
        return page, max(len(matching) - offset - len(page), 0)

    def usage_rows(self, company: str | None) -> list[UsageRow]:
        return [UsageRow(run.id, run.kind, run.request.get("agent"), run.company, run.status, run.usage,
                         run.estimated_usd, run.created_at, run.started_at, run.finished_at)
                for _, run in sorted(self._runs.items(), reverse=True) if company in (None, run.company)]

    def started_by(self, run_id: int) -> list[Run]:
        return [run for _, run in sorted(self._runs.items()) if run.started_by == run_id]

    def start(self, run_id: int) -> None:
        self._change(run_id, ("queued",), status="running", started_at=datetime.now(UTC))

    def finish(self, run_id: int, status: RunStatus, error: str | None, result: str | None,
               conversation: str | None) -> None:
        with self._lock:
            run = self._runs.get(run_id)
            if run is None or run.status not in ACTIVE_STATUSES:
                return
            self._add(run_id, None, "run_finished", {"outcome": status, "error": error})
            self._runs[run_id] = replace(run, status=status, error=error, result=result, conversation=conversation,
                                         finished_at=datetime.now(UTC))

    def set_usage(self, run_id: int, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        self._change(run_id, ANY_STATUS,
                     usage=tuple(usage), estimated_usd=estimated_usd)

    def request_cancel(self, run_id: int) -> None:
        self._change(run_id, ACTIVE_STATUSES, cancel_requested=True)

    def add_event(self, run_id: int, step: str | None, kind: str, payload: Mapping[str, object]) -> RunEvent:
        with self._lock:
            if run_id not in self._runs:
                raise UnknownRun(run_id)
            return self._add(run_id, step, kind, payload)

    def _add(self, run_id: int, step: str | None, kind: str, payload: Mapping[str, object]) -> RunEvent:
        events = self._events[run_id]
        event = RunEvent(run_id, len(events) + 1, datetime.now(UTC), step, kind, deepcopy(dict(payload)))
        events.append(event)
        return event

    def events(self, run_id: int, after: int, limit: int) -> tuple[list[RunEvent], int]:
        later = [event for event in self._events.get(run_id, []) if event.seq > after]
        return later[:limit], max(len(later) - limit, 0)

    def add_steps(self, run_id: int, steps: Sequence[RunStep]) -> None:
        with self._lock:
            stored = self._steps.setdefault(run_id, {})
            for step in steps:
                stored.setdefault(step.key, replace(step, run_id=run_id))

    def start_step(self, run_id: int, key: str) -> None:
        self._change_step(run_id, key, lambda step: replace(
            step, status="running", attempts=step.attempts + 1, outcome=None, error=None, text=None, findings=(),
            reported=False, started_at=datetime.now(UTC), finished_at=None))

    def finish_step(self, run_id: int, key: str, finished: RunStep) -> None:
        self._change_step(run_id, key, lambda step: replace(
            step, status=finished.status, outcome=finished.outcome, error=finished.error, text=finished.text,
            conversation=finished.conversation, usage=finished.usage, estimated_usd=finished.estimated_usd,
            finished_at=datetime.now(UTC)))

    def set_step_usage(self, run_id: int, key: str, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        self._change_step(run_id, key, lambda step: replace(step, usage=tuple(usage), estimated_usd=estimated_usd))

    def set_findings(self, run_id: int, key: str, findings: Sequence[str]) -> None:
        self._change_step(run_id, key, lambda step: replace(step, findings=tuple(findings), reported=True))

    def steps(self, run_id: int) -> list[RunStep]:
        with self._lock:
            return sorted(self._steps.get(run_id, {}).values(), key=lambda step: (step.position, step.key))

    def fail_running_steps(self, run_id: int, error: str) -> None:
        for step in self.steps(run_id):
            if step.status == "running":
                self._change_step(run_id, step.key, lambda each: replace(
                    each, status="failed", error=error, finished_at=datetime.now(UTC)))

    def reopen(self, run_id: int, budget_usd: float) -> None:
        self._change(run_id, CONTINUABLE_STATUSES, status="queued", budget_usd=budget_usd, error=None,
                     result=None, conversation=None, cancel_requested=False, finished_at=None)

    def _change_step(self, run_id: int, key: str, change: Callable[[RunStep], RunStep]) -> None:
        with self._lock:
            stored = self._steps.get(run_id, {})
            if key in stored:
                stored[key] = change(stored[key])

    def _change(self, run_id: int, statuses: Sequence[str], **changes) -> None:
        with self._lock:
            run = self._runs.get(run_id)
            if run is not None and run.status in statuses:
                self._runs[run_id] = replace(run, **changes)


class FakeAgentDefinitions:
    def __init__(self, *definitions: AgentDefinition) -> None:
        self._definitions = {definition.name: definition for definition in definitions}

    def get(self, name: str) -> AgentDefinition:
        if name not in self._definitions:
            raise UnknownAgent(name, self.names())
        return self._definitions[name]

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._definitions))


@dataclass(frozen=True)
class Say:
    text: str


@dataclass(frozen=True)
class Call:
    """`answer` is the tool's canned result; a runner given `call_tool` takes the real one instead."""

    tool: str
    arguments: str = "{}"
    answer: str = "done"


@dataclass(frozen=True)
class Spend:
    usage: ModelUsage
    usd: float


@dataclass(frozen=True)
class Fail:
    reason: str


@dataclass(frozen=True)
class WaitForCancel:
    pass


@dataclass(frozen=True)
class Report:
    """The agent calls `report_findings` from its step."""

    findings: tuple[str, ...] = ()


AgentAction = Say | Call | Spend | Fail | WaitForCancel | Report


class FakeAgentRunner:
    """Plays its script once for every task; an agent named in `scripts` plays its own."""

    def __init__(self, *script: AgentAction, scripts: Mapping[str, Sequence[AgentAction]] | None = None,
                 run_scope: RunScopeOperations | None = None,
                 call_tool: Callable[[AgentTask, str, dict], dict] | None = None) -> None:
        self.script = script
        self.scripts = dict(scripts or {})
        self.run_scope = run_scope
        self.call_tool = call_tool
        self.tasks: list[AgentTask] = []
        self.offered: frozenset[str] = frozenset()
        self.carried: list[str] = []
        self._conversations = 0
        self._lock = threading.Lock()

    def run(self, task: AgentTask, on_event: Callable[[AgentEvent], None],
            cancelled: Callable[[], bool]) -> AgentResult:
        self.tasks.append(task)
        self.offered = frozenset(task.tools) | ({"web_search"} if task.web_search else set())
        conversation = self._conversation(task.conversation)
        text, usage, usd = "", {}, 0.0

        def ended(outcome: Outcome, error: str | None = None) -> AgentResult:
            return AgentResult(text, outcome, error, tuple(usage.values()), usd, conversation)

        for action in self.scripts.get(task.agent, self.script):
            deadline = time.monotonic() + 5
            while isinstance(action, WaitForCancel) and not cancelled():
                assert time.monotonic() < deadline, "the task was never cancelled"
                time.sleep(0.001)
            if cancelled():
                return ended("cancelled")
            match action:
                case Say(text=said):
                    text = said
                    on_event(AgentEvent("text", said))
                case Call():
                    self._call(task, action, on_event)
                case Spend(usage=spent):
                    usage[spent.model] = _added(usage.get(spent.model), spent)
                    usd += action.usd
                    on_event(AgentEvent("usage", usage=tuple(usage.values()), estimated_usd=usd))
                    if usd >= task.budget_usd:
                        return ended("budget_reached")
                case Report(findings=findings):
                    self.run_scope.report_findings(run_id=task.run_id, step=task.step, findings=list(findings))
                case Fail(reason=reason):
                    return ended("failed", reason)
        return ended("completed")

    def _call(self, task: AgentTask, call: Call, on_event: Callable[[AgentEvent], None]) -> None:
        offered = call.tool in self.offered
        on_event(AgentEvent("tool_call", call.arguments, call.tool))
        if not offered:
            on_event(AgentEvent("tool_result", "no such tool", call.tool, failed=True))
            return
        self.carried.append(f"{task.run_id}:{task.step}")
        text, failed = call.answer, False
        if self.call_tool is not None:
            answer = self.call_tool(task, call.tool, json.loads(call.arguments))
            text, failed = json.dumps(answer), "error" in answer
        on_event(AgentEvent("tool_result", text, call.tool, failed=failed))

    def _conversation(self, asked: str | None) -> str:
        with self._lock:
            known = {f"conversation-{number}" for number in range(1, self._conversations + 1)}
            if asked in known:
                return asked
            self._conversations += 1
            return f"conversation-{self._conversations}"


def _added(before: ModelUsage | None, more: ModelUsage) -> ModelUsage:
    if before is None:
        return more
    return ModelUsage(more.model, before.input_tokens + more.input_tokens, before.output_tokens + more.output_tokens,
                      before.cache_read_tokens + more.cache_read_tokens,
                      before.cache_write_tokens + more.cache_write_tokens)

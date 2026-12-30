import asyncio
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from solidus.agent_runtimes.claude_sdk.session import (
    AgentRuntime,
    Ended,
    Said,
    Session,
    SessionMessage,
    SessionRequest,
    Started,
    StepUsage,
    ToolAnswered,
    ToolCalled,
    ToolServer,
)
from solidus.agent_runtimes.claude_sdk.spend import ConversationSpend, Spent, used
from solidus.runs.ports.facade import AgentEvent, AgentResult, AgentTask, ModelUsage, Tier

SERVER_NAME = "research"
TOOL_PREFIX = f"mcp__{SERVER_NAME}__"
WEB_SEARCH = "WebSearch"
LONGEST_TOOL_TEXT = 500


@dataclass(frozen=True)
class RunnerSettings:
    models: Mapping[Tier, str]
    service_tools: frozenset[str]
    tools_url: str
    run_header: str
    state_dir: Path


@dataclass(frozen=True)
class Patience:
    """Seconds between two looks at `cancelled`, and what a cancelled agent gets to report its usage and to exit."""

    poll: float = 1.0
    result: float = 1.5
    close: float = 1.0


class ClaudeAgentRunner:
    def __init__(self, runtime: AgentRuntime, settings: RunnerSettings, patience: Patience = Patience()) -> None:
        self._runtime = runtime
        self._settings = settings
        self._patience = patience
        self._spend = ConversationSpend(settings.state_dir / "spend")

    def run(self, task: AgentTask, on_event: Callable[[AgentEvent], None],
            cancelled: Callable[[], bool]) -> AgentResult:
        request = self._request(task)
        before = Spent() if request.conversation is None else self._spend.take(request.conversation)
        progress = Progress(task, self._settings.tools_url, on_event, self._spend, before)
        asyncio.run(self._work(self._runtime.open(request), progress, cancelled))
        return progress.result()

    def _request(self, task: AgentTask) -> SessionRequest:
        settings = self._settings
        known = task.conversation is not None and self._runtime.knows(task.conversation)
        built_in = (WEB_SEARCH,) if task.web_search else ()
        headers = ((settings.run_header, f"{task.run_id}:{task.step}"),)
        # Allowing a tool only approves it: the runtime hides a served tool only when it is denied by name
        others = sorted(settings.service_tools - set(task.tools)) if task.tools else ()
        return SessionRequest(
            prompt=task.resume_input if known and task.resume_input else task.input,
            instructions=task.instructions,
            model=settings.models[task.tier],
            effort=task.effort,
            budget_usd=task.budget_usd,
            conversation=task.conversation if known else None,
            built_in_tools=built_in,
            allowed_tools=(*(TOOL_PREFIX + tool for tool in task.tools), *built_in),
            disallowed_tools=tuple(TOOL_PREFIX + tool for tool in others),
            server=ToolServer(SERVER_NAME, settings.tools_url, headers) if task.tools else None,
        )

    async def _work(self, session: Session, progress: "Progress", cancelled: Callable[[], bool]) -> None:
        clock = asyncio.get_running_loop().time
        messages = session.messages()
        reading = asyncio.create_task(_next(messages))
        interrupting: asyncio.Task | None = None
        give_up_at = 0.0
        try:
            while not progress.over:
                if interrupting is None and cancelled():
                    progress.cancelled = True
                    interrupting = asyncio.create_task(_interrupt(session))
                    give_up_at = clock() + self._patience.result
                wait = self._patience.poll if interrupting is None else give_up_at - clock()
                if wait <= 0:
                    return
                done, _ = await asyncio.wait({reading}, timeout=wait)
                if not done:
                    continue
                if reading.exception() is not None:
                    progress.fail(str(reading.exception()) or type(reading.exception()).__name__)
                elif (message := reading.result()) is None:
                    return
                else:
                    progress.take(message)
                    reading = asyncio.create_task(_next(messages))
        finally:
            for task in (reading, interrupting):
                if task is not None:
                    await _stop(task)
            closing = asyncio.create_task(session.close())
            await asyncio.wait({closing}, timeout=self._patience.close if progress.cancelled else None)
            await _stop(closing)


async def _next(messages: AsyncIterator[SessionMessage]) -> SessionMessage | None:
    return await anext(messages, None)


async def _interrupt(session: Session) -> None:
    with suppress(Exception):
        await session.interrupt()


async def _stop(task: asyncio.Task) -> None:
    # One cancellation lets the runtime finish its own clean-up; the next ones end that too
    while not task.done():
        task.cancel()
        await asyncio.wait({task}, timeout=0.1)
    if not task.cancelled():
        task.exception()


class Progress:
    """What a task has reported so far, passed on as events."""

    def __init__(self, task: AgentTask, tools_url: str, on_event: Callable[[AgentEvent], None],
                 spend: ConversationSpend, before: Spent) -> None:
        self.cancelled = False
        self.over = False
        self._task = task
        self._tools_url = tools_url
        self._on_event = on_event
        self._spend = spend
        self._before = before
        self._conversation: str | None = None
        self._text = ""
        self._error: str | None = None
        self._ended: Ended | None = None
        self._tools: dict[str, str] = {}
        self._steps: dict[str, ModelUsage] = {}
        self._spent = Spent()

    def take(self, message: SessionMessage) -> None:
        match message:
            case Started():
                self._conversation = message.conversation
                if message.unreachable:
                    self.fail(f"the agent could not connect to the service's tools at {self._tools_url}")
            case Said(text=text):
                self._text = text
                self._on_event(AgentEvent("text", text))
            case ToolCalled():
                tool = self._tools[message.call_id] = _tool_name(message.tool)
                self._on_event(AgentEvent("tool_call", message.arguments[:LONGEST_TOOL_TEXT], tool))
            case ToolAnswered():
                self._on_event(AgentEvent("tool_result", message.answer[:LONGEST_TOOL_TEXT],
                                          self._tools.get(message.call_id), message.failed))
            case StepUsage():
                self._take_step(message)
            case Ended():
                self._take_end(message)

    def fail(self, reason: str) -> None:
        self._error = reason
        self.over = True

    def result(self) -> AgentResult:
        ended = self._ended
        error = self._error
        if self.cancelled:
            outcome, error = "cancelled", None
        elif error is not None:
            outcome = "failed"
        elif ended is None:
            outcome, error = "failed", "the agent runtime ended without a result"
        elif ended.ended_by == "error":
            outcome, error = "failed", ended.reason
        elif ended.ended_by == "budget" or self._spent.estimated_usd >= self._task.budget_usd:
            outcome = "budget_reached"
        else:
            outcome = "completed"
        return AgentResult(self._text, outcome, error, self._spent.usage, self._spent.estimated_usd, self._conversation)

    def _take_step(self, step: StepUsage) -> None:
        first = step.message_id not in self._steps
        self._steps[step.message_id] = step.usage
        self._spent = Spent(used(self._steps.values()))
        if first and self._spent.usage:
            self._on_event(AgentEvent("usage", usage=self._spent.usage))

    def _take_end(self, ended: Ended) -> None:
        self.over = True
        self._ended = ended
        self._conversation = ended.conversation
        self._text = ended.text or self._text
        # A runtime that crashed reports no totals; the steps' own counts are then the best there is
        if ended.usage:
            total = Spent(ended.usage, ended.estimated_usd)
            self._spent = self._spend.of_this_task(ended.conversation, self._before, total)
        self._on_event(AgentEvent("usage", usage=self._spent.usage, estimated_usd=self._spent.estimated_usd))


def _tool_name(name: str) -> str:
    return "web_search" if name == WEB_SEARCH else name.removeprefix(TOOL_PREFIX)

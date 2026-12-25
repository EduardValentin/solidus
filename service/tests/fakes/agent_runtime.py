import asyncio
from collections.abc import AsyncIterator
from dataclasses import astuple

from fakes.runs import AgentAction, Call, Fail, Say, Spend, WaitForCancel
from solidus.agent_runtimes.claude_sdk.session import (
    Ended,
    Said,
    SessionMessage,
    SessionRequest,
    Started,
    StepUsage,
    ToolAnswered,
    ToolCalled,
)
from solidus.runs.ports.facade import ModelUsage


class ScriptedRuntime:
    """Stands in for the SDK: plays a script and, like the SDK, counts a conversation's totals across its sessions."""

    def __init__(self, *script: AgentAction, serves: frozenset[str] = frozenset(), unreachable: bool = False) -> None:
        self.script = script
        self.serves = serves
        self.unreachable = unreachable
        self.requests: list[SessionRequest] = []
        self.closed = 0
        self.totals: dict[str, list[Spend]] = {}

    def knows(self, conversation: str) -> bool:
        return conversation in self.totals

    def open(self, request: SessionRequest) -> "ScriptedSession":
        self.requests.append(request)
        conversation = request.conversation or f"session-{len(self.totals) + 1}"
        return ScriptedSession(self, request, conversation)

    def offered(self, request: SessionRequest) -> set[str]:
        served = {f"mcp__{request.server.name}__{tool}" for tool in self.serves} if request.server else set()
        return (served | set(request.built_in_tools)) - set(request.disallowed_tools)


class ScriptedSession:
    def __init__(self, runtime: ScriptedRuntime, request: SessionRequest, conversation: str) -> None:
        self._runtime, self._request, self._conversation = runtime, request, conversation
        self._interrupted = asyncio.Event()

    async def messages(self) -> AsyncIterator[SessionMessage]:
        runtime, request = self._runtime, self._request
        spent = runtime.totals.setdefault(self._conversation, [])
        earlier = len(spent)
        yield Started(self._conversation, (request.server.name,) if runtime.unreachable and request.server else ())
        text = ""
        for number, action in enumerate(runtime.script):
            match action:
                case Say(text=text):
                    yield Said(text)
                case Call():
                    name = self._full_name(action.tool)
                    allowed = name in runtime.offered(request) and name in request.allowed_tools
                    yield ToolCalled(str(number), name, action.arguments)
                    yield ToolAnswered(str(number), action.answer if allowed else "no such tool", not allowed)
                case Spend(usage=usage):
                    spent.append(action)
                    yield StepUsage(f"message-{len(spent)}", usage)
                    if sum(spend.usd for spend in spent[earlier:]) >= request.budget_usd:
                        yield self._ended("budget", "")
                        return
                case Fail(reason=reason):
                    yield self._ended("error", text, reason)
                    return
                case WaitForCancel():
                    await self._interrupted.wait()
                    yield self._ended("error", text, "interrupted")
                    return
        yield self._ended("answer", text)

    async def interrupt(self) -> None:
        self._interrupted.set()

    async def close(self) -> None:
        self._runtime.closed += 1

    def _full_name(self, tool: str) -> str:
        if tool in self._runtime.serves and self._request.server:
            return f"mcp__{self._request.server.name}__{tool}"
        return "WebSearch" if tool == "web_search" else tool

    def _ended(self, by: str, text: str, reason: str | None = None) -> Ended:
        spent = self._runtime.totals[self._conversation]
        models: dict[str, list[int]] = {}
        for spend in spent:
            model, *counts = astuple(spend.usage)
            models[model] = [before + more for before, more in zip(models.get(model, [0] * 4), counts)]
        usage = tuple(ModelUsage(model, *counts) for model, counts in models.items())
        return Ended(self._conversation, by, text, reason, usage, sum(spend.usd for spend in spent))

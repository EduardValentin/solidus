from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal, Protocol

from solidus.runs.ports.facade import Effort, ModelUsage


@dataclass(frozen=True)
class ToolServer:
    name: str
    url: str
    headers: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class SessionRequest:
    prompt: str
    instructions: str
    model: str
    effort: Effort
    budget_usd: float
    conversation: str | None
    built_in_tools: tuple[str, ...]
    allowed_tools: tuple[str, ...]
    disallowed_tools: tuple[str, ...]
    server: ToolServer | None


@dataclass(frozen=True)
class Started:
    conversation: str
    unreachable: tuple[str, ...] = ()


@dataclass(frozen=True)
class Said:
    text: str


@dataclass(frozen=True)
class ToolCalled:
    call_id: str
    tool: str
    arguments: str


@dataclass(frozen=True)
class ToolAnswered:
    call_id: str
    answer: str
    failed: bool


@dataclass(frozen=True)
class StepUsage:
    message_id: str
    usage: ModelUsage


@dataclass(frozen=True)
class Ended:
    """The totals count everything the conversation ever used, not only this session."""

    conversation: str
    ended_by: Literal["answer", "budget", "error"]
    text: str
    reason: str | None
    usage: tuple[ModelUsage, ...]
    estimated_usd: float


SessionMessage = Started | Said | ToolCalled | ToolAnswered | StepUsage | Ended


class Session(Protocol):
    def messages(self) -> AsyncIterator[SessionMessage]:
        """Starts the work at the first read; the last message is Ended unless the runtime broke."""

    async def interrupt(self) -> None: ...

    async def close(self) -> None: ...


class AgentRuntime(Protocol):
    def knows(self, conversation: str) -> bool: ...

    def open(self, request: SessionRequest) -> Session: ...

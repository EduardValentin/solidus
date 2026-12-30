from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

Tier = Literal["small", "medium", "large"]
Effort = Literal["low", "medium", "high"]
Outcome = Literal["completed", "budget_reached", "cancelled", "failed"]


@dataclass(frozen=True)
class ModelUsage:
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int


@dataclass(frozen=True)
class AgentTask:
    run_id: int
    step: str
    agent: str
    instructions: str
    input: str
    tools: tuple[str, ...]
    web_search: bool
    tier: Tier
    effort: Effort
    budget_usd: float
    conversation: str | None
    resume_input: str | None = None


@dataclass(frozen=True)
class AgentEvent:
    kind: Literal["text", "tool_call", "tool_result", "usage"]
    text: str = ""
    tool: str | None = None
    failed: bool = False
    usage: tuple[ModelUsage, ...] = ()
    estimated_usd: float | None = None


@dataclass(frozen=True)
class AgentResult:
    text: str
    outcome: Outcome
    error: str | None
    usage: tuple[ModelUsage, ...]
    estimated_usd: float
    conversation: str | None


@dataclass(frozen=True)
class AgentDefinition:
    name: str
    description: str
    instructions: str
    tools: tuple[str, ...]
    tier: Tier
    effort: Effort
    web_search: bool


class AgentRunner(Protocol):
    def run(self, task: AgentTask, on_event: Callable[[AgentEvent], None],
            cancelled: Callable[[], bool]) -> AgentResult: ...


class AgentDefinitions(Protocol):
    def get(self, name: str) -> AgentDefinition: ...

    def names(self) -> tuple[str, ...]: ...

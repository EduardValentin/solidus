import json
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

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


class ClaudeCodeRuntime:
    def __init__(self, state_dir: Path) -> None:
        # The runtime resolves a relative folder against its own working directory
        self._state_dir = state_dir.resolve()

    def knows(self, conversation: str) -> bool:
        try:
            UUID(conversation)
        except ValueError:
            return False
        for path in _config_dir(self._state_dir).glob(f"projects/*/{conversation}.jsonl"):
            try:
                if path.is_file() and path.stat().st_size:
                    return True
            except OSError:
                continue
        return False

    def open(self, request: SessionRequest) -> "ClaudeSession":
        return ClaudeSession(request, self._state_dir)


class ClaudeSession:
    def __init__(self, request: SessionRequest, state_dir: Path) -> None:
        self._prompt = request.prompt
        self._options = options_of(request, state_dir)
        self._client = ClaudeSDKClient(self._options)

    async def messages(self) -> AsyncIterator[SessionMessage]:
        Path(self._options.cwd).mkdir(parents=True, exist_ok=True)
        await self._client.connect()
        await self._client.query(self._prompt)
        async for message in self._client.receive_response():
            for part in translated(message):
                yield part

    async def interrupt(self) -> None:
        await self._client.interrupt()

    async def close(self) -> None:
        await self._client.disconnect()


def options_of(request: SessionRequest, state_dir: Path) -> ClaudeAgentOptions:
    server = request.server
    # Startup then waits for the tools, so the first message can say that the server did not answer
    servers = {} if server is None else {
        server.name: {"type": "http", "url": server.url, "headers": dict(server.headers), "alwaysLoad": True},
    }
    return ClaudeAgentOptions(
        tools=list(request.built_in_tools),
        allowed_tools=list(request.allowed_tools),
        disallowed_tools=list(request.disallowed_tools),
        permission_mode="dontAsk",
        mcp_servers=servers,
        strict_mcp_config=True,
        setting_sources=[],
        # Without it the runtime expands an @path or a /command inside the prompt
        verbatim_prompts=True,
        system_prompt={"type": "custom", "prompt": request.instructions, "snapshot": False},
        model=request.model,
        effort=request.effort,
        max_budget_usd=request.budget_usd,
        resume=request.conversation,
        cwd=state_dir / "work",
        env={"CLAUDE_CONFIG_DIR": str(_config_dir(state_dir))},
    )


def translated(message: object) -> list[SessionMessage]:
    match message:
        case SystemMessage(subtype="init", data=data):
            unreachable = tuple(server["name"] for server in data.get("mcp_servers", ())
                                if server["status"] in ("failed", "needs-auth"))
            return [Started(data["session_id"], unreachable)]
        case AssistantMessage():
            return _step_usage(message) + [part for block in message.content for part in _from_agent(block)]
        case UserMessage(content=list(blocks)):
            return [ToolAnswered(block.tool_use_id, _text_of(block.content), bool(block.is_error))
                    for block in blocks if isinstance(block, ToolResultBlock)]
        case ResultMessage():
            return [_ended(message)]
    return []


def _step_usage(message: AssistantMessage) -> list[SessionMessage]:
    if message.message_id is None or message.usage is None:
        return []
    counts = (message.usage.get(key) or 0 for key in (
        "input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return [StepUsage(message.message_id, ModelUsage(message.model, *counts))]


def _from_agent(block: object) -> list[SessionMessage]:
    match block:
        case TextBlock(text=text):
            return [Said(text)]
        case ToolUseBlock():
            return [ToolCalled(block.id, block.name, json.dumps(block.input, ensure_ascii=False))]
    return []


def _text_of(content: str | list[dict] | None) -> str:
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content)
    return content or ""


def _ended(result: ResultMessage) -> Ended:
    usage = tuple(
        ModelUsage(model, counts["inputTokens"], counts["outputTokens"], counts["cacheReadInputTokens"],
                   counts["cacheCreationInputTokens"])
        for model, counts in (result.model_usage or {}).items())
    ended_by, reason = "answer", None
    if result.subtype == "error_max_budget_usd":
        ended_by = "budget"
    elif result.stop_reason == "refusal":
        ended_by, reason = "error", "the model declined the task"
    elif result.is_error or result.subtype != "success":
        ended_by, reason = "error", "; ".join(result.errors or ()) or result.result or result.subtype
    return Ended(result.session_id, ended_by, result.result or "", reason, usage, result.total_cost_usd or 0.0)


def _config_dir(state_dir: Path) -> Path:
    return state_dir / "claude"

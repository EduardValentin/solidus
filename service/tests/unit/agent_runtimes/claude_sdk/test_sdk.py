from dataclasses import replace

import pytest
from claude_agent_sdk import (
    AssistantMessage,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

from solidus.agent_runtimes.claude_sdk.sdk import ClaudeCodeRuntime, options_of, translated
from solidus.agent_runtimes.claude_sdk.session import (
    Ended,
    Said,
    SessionRequest,
    Started,
    StepUsage,
    ToolAnswered,
    ToolCalled,
    ToolServer,
)
from solidus.runs.ports.facade import ModelUsage

SESSION = "5b3f2c1a-8d4e-4f6b-9a7c-2e1d0f9b8a6c"
REQUEST = SessionRequest(
    "Read revenue.", "You read figures.", "model-s", "low", 2.0, SESSION, (), ("mcp__research__read_data",),
    ("mcp__research__cancel_run",), ToolServer("research", "http://tools.example/mcp", (("X-Research-Run", "7:agent"),)),
)
TOTALS = {"model-s": {"inputTokens": 1, "outputTokens": 2, "cacheReadInputTokens": 3, "cacheCreationInputTokens": 4}}


def result(**changes):
    return ResultMessage(**{
        "subtype": "success", "duration_ms": 1, "duration_api_ms": 1, "is_error": False, "num_turns": 1,
        "session_id": SESSION, "total_cost_usd": 0.5, "result": "Done.", "model_usage": TOTALS, **changes,
    })


def test_the_agent_is_shut_off_from_everything_the_request_does_not_name(tmp_path):
    options = options_of(REQUEST, tmp_path)

    assert (options.tools, options.setting_sources, options.strict_mcp_config) == ([], [], True)
    assert (options.permission_mode, options.verbatim_prompts) == ("dontAsk", True)
    assert options.allowed_tools == ["mcp__research__read_data"]
    assert options.disallowed_tools == ["mcp__research__cancel_run"]
    assert options.mcp_servers == {"research": {
        "type": "http", "url": "http://tools.example/mcp", "headers": {"X-Research-Run": "7:agent"}, "alwaysLoad": True,
    }}


def test_the_request_reaches_the_options(tmp_path):
    options = options_of(REQUEST, tmp_path)

    assert (options.model, options.effort, options.max_budget_usd, options.resume, options.system_prompt) == (
        "model-s", "low", 2.0, SESSION, {"type": "custom", "prompt": "You read figures.", "snapshot": False})
    assert options.cwd.is_relative_to(tmp_path) and options.env["CLAUDE_CONFIG_DIR"].startswith(str(tmp_path))
    assert options_of(replace(REQUEST, server=None, built_in_tools=("WebSearch",)), tmp_path).tools == ["WebSearch"]
    assert options_of(replace(REQUEST, server=None), tmp_path).mcp_servers == {}


def test_a_conversation_is_known_while_its_transcript_exists(tmp_path):
    runtime = ClaudeCodeRuntime(tmp_path)
    transcripts = tmp_path / "claude" / "projects" / "work"
    transcripts.mkdir(parents=True)
    transcript = transcripts / f"{SESSION}.jsonl"
    transcript.touch()
    assert not runtime.knows(SESSION)
    transcript.write_text('{"type":"assistant"}\n')

    assert runtime.knows(SESSION)
    assert not runtime.knows("0b3f2c1a-8d4e-4f6b-9a7c-2e1d0f9b8a6c")
    assert not runtime.knows("*") and not runtime.knows("../work")


def test_a_start_names_the_tool_servers_that_did_not_answer():
    servers = [{"name": "research", "status": "failed"}, {"name": "other", "status": "connected"}]

    assert translated(SystemMessage("init", {"session_id": SESSION, "mcp_servers": servers})) == [
        Started(SESSION, ("research",))]
    assert translated(SystemMessage("thinking_tokens", {})) == []


def test_an_assistant_message_gives_its_usage_text_and_calls():
    usage = {"input_tokens": 1, "output_tokens": 2, "cache_read_input_tokens": 3, "cache_creation_input_tokens": 4}
    message = AssistantMessage(
        [ThinkingBlock("Hm.", "s"), TextBlock("Reading."), ToolUseBlock("c1", "mcp__research__read_data", {"a": "é"})],
        "model-s", usage=usage, message_id="m1")

    assert translated(message) == [
        StepUsage("m1", ModelUsage("model-s", 1, 2, 3, 4)), Said("Reading."),
        ToolCalled("c1", "mcp__research__read_data", '{"a": "é"}')]


@pytest.mark.parametrize("content", ["3 rows", [{"type": "text", "text": "3 "}, {"type": "text", "text": "rows"}]])
def test_a_tool_answer_is_read_as_text(content):
    assert translated(UserMessage([ToolResultBlock("c1", content)])) == [ToolAnswered("c1", "3 rows", False)]
    assert translated(UserMessage([ToolResultBlock("c1", None, True)])) == [ToolAnswered("c1", "", True)]
    assert translated(UserMessage("typed")) == []


def test_a_result_carries_the_totals():
    assert translated(result()) == [
        Ended(SESSION, "answer", "Done.", None, (ModelUsage("model-s", 1, 2, 3, 4),), 0.5)]
    assert translated(result(total_cost_usd=None, model_usage=None))[0].usage == ()


@pytest.mark.parametrize("changes, ended_by, reason", [
    ({"subtype": "error_max_budget_usd", "is_error": True, "result": None}, "budget", None),
    ({"is_error": True, "result": "You've hit your limit"}, "error", "You've hit your limit"),
    ({"subtype": "error_during_execution", "is_error": True, "result": None, "errors": ["a", "b"]}, "error", "a; b"),
    ({"subtype": "error_during_execution", "is_error": True, "result": None}, "error", "error_during_execution"),
    ({"stop_reason": "refusal", "result": ""}, "error", "the model declined the task"),
])
def test_a_result_says_why_the_agent_ended(changes, ended_by, reason):
    [ended] = translated(result(**changes))

    assert (ended.ended_by, ended.reason) == (ended_by, reason)

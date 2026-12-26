import asyncio
import time

import pytest

from port_contracts.agent_runner import *  # noqa: F401,F403
from port_contracts.agent_runner import a_task, LARGE, play, SERVICE_TOOLS, SMALL
from fakes import Call, Say, Spend
from fakes.agent_runtime import ScriptedRuntime, ScriptedSession
from solidus.agent_runtimes.claude_sdk.runner import ClaudeAgentRunner, Patience, RunnerSettings
from solidus.agent_runtimes.claude_sdk.session import Said, Started
from solidus.runs.ports.facade import ModelUsage

MODELS = {"small": "model-s", "medium": "model-m", "large": "model-l"}
URL = "http://tools.example/mcp"
IMPATIENT = Patience(poll=0.01, result=0.05, close=0.05)


class ScriptedRunner(ClaudeAgentRunner):
    def __init__(self, runtime, state_dir):
        settings = RunnerSettings(MODELS, SERVICE_TOOLS, URL, "X-Research-Run", state_dir)
        super().__init__(runtime, settings, IMPATIENT)
        self.runtime = runtime
        self.carried = []

    def run(self, task, on_event, cancelled):
        def heard(event):
            if event.kind == "tool_result" and not event.failed:
                self.carried.append(dict(self.runtime.requests[-1].server.headers)["X-Research-Run"])
            on_event(event)

        return super().run(task, heard, cancelled)

    @property
    def offered(self):
        request = self.runtime.requests[-1]
        names = self.runtime.offered(request) & set(request.allowed_tools)
        return {"web_search" if name == "WebSearch" else name.removeprefix("mcp__research__") for name in names}


@pytest.fixture
def scripted(tmp_path):
    return lambda *script, **options: ScriptedRunner(ScriptedRuntime(*script, serves=SERVICE_TOOLS, **options), tmp_path)


@pytest.mark.parametrize("tier, model", MODELS.items())
def test_a_tier_is_mapped_to_its_model(scripted, tier, model):
    runner = scripted()

    play(runner, a_task(tier=tier, effort="high"))

    assert (runner.runtime.requests[-1].model, runner.runtime.requests[-1].effort) == (model, "high")


def test_usage_names_the_model_that_answered_not_the_family_asked_for(tmp_path):
    answered = ModelUsage("claude-opus-5-6", 1, 2, 3, 4)
    settings = RunnerSettings({"large": "opus"}, SERVICE_TOOLS, URL, "X-Research-Run", tmp_path)
    runtime = ScriptedRuntime(Spend(answered, 0.5), serves=SERVICE_TOOLS)

    result, events = play(ClaudeAgentRunner(runtime, settings, IMPATIENT), a_task(tier="large"))

    assert runtime.requests[-1].model == "opus"
    assert result.usage == (answered,)
    assert [event.usage for event in events if event.kind == "usage"][-1] == (answered,)


def test_the_run_id_is_attached_by_the_runner(scripted):
    runner = scripted()

    play(runner, a_task(run_id=41, step="agent"))

    [request] = runner.runtime.requests
    assert (request.server.url, request.server.headers) == (URL, (("X-Research-Run", "41:agent"),))
    assert "41" not in request.prompt + request.instructions


def test_every_other_service_tool_is_denied_by_name(scripted):
    runner = scripted()

    play(runner, a_task(tools=("read_data", "read_table")))

    [request] = runner.runtime.requests
    assert request.allowed_tools == ("mcp__research__read_data", "mcp__research__read_table")
    assert request.disallowed_tools == ("mcp__research__cancel_run", "mcp__research__collect_company")


def test_a_task_without_service_tools_gets_no_tool_server(scripted):
    runner = scripted(Say("Hello."), unreachable=True)

    result, _ = play(runner, a_task(tools=(), web_search=True))

    [request] = runner.runtime.requests
    assert (request.server, request.built_in_tools, request.allowed_tools) == (None, ("WebSearch",), ("WebSearch",))
    assert result.outcome == "completed"


def test_a_tool_server_that_does_not_answer_fails_the_task(scripted):
    result, _ = play(scripted(Say("Guessing."), unreachable=True))

    assert (result.outcome, result.text) == ("failed", "")
    assert result.error == f"the agent could not connect to the service's tools at {URL}"


def test_a_continued_conversation_counts_only_its_own_spend(scripted):
    runner = scripted(Spend(SMALL, 0.25))
    first = play(runner)[0]
    runner.runtime.script = (Spend(LARGE, 0.5),)

    second = play(runner, a_task(conversation=first.conversation))[0]

    assert (second.usage, second.estimated_usd) == ((LARGE,), 0.5)


def test_totals_that_were_not_carried_over_are_taken_as_they_are(scripted):
    runner = scripted(Spend(SMALL, 0.25))
    first = play(runner)[0]
    runner.runtime.totals[first.conversation].clear()
    runner.runtime.script = (Spend(SMALL, 0.125),)

    second = play(runner, a_task(conversation=first.conversation))[0]

    assert (second.usage, second.estimated_usd) == ((SMALL,), 0.125)


def test_a_session_after_one_that_broke_is_counted_whole(scripted):
    runner = scripted(Spend(SMALL, 0.25))
    first = play(runner)[0]
    opened = runner.runtime.open
    with_session(runner, BreakingSession)
    play(runner, a_task(conversation=first.conversation))
    runner.runtime.open = opened
    runner.runtime.totals[first.conversation].clear()
    runner.runtime.script = (Spend(LARGE, 0.5),)

    third = play(runner, a_task(conversation=first.conversation))[0]

    assert (third.usage, third.estimated_usd) == ((LARGE,), 0.5)


def test_an_answer_that_uses_up_the_budget_ends_budget_reached(scripted):
    runner = scripted(Spend(SMALL, 0.2), Say("Done."))

    result, _ = play(runner, a_task(budget_usd=0.2))

    assert result.outcome == "budget_reached"


def test_long_arguments_and_answers_are_cut(scripted):
    _, events = play(scripted(Call("read_data", "a" * 900, "b" * 900)))

    assert [event.text for event in events if event.tool] == ["a" * 500, "b" * 500]


class SilentSession(ScriptedSession):
    async def messages(self):
        yield Started("session-1")
        await asyncio.sleep(60)

    async def interrupt(self):
        await asyncio.sleep(60)

    async def close(self):
        await super().close()
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            await asyncio.sleep(60)


class BreakingSession(ScriptedSession):
    async def messages(self):
        yield Started("session-1")
        yield Said("Working.")
        raise RuntimeError("the runtime crashed")


class LeavingSession(ScriptedSession):
    async def messages(self):
        yield Started("session-1")


def with_session(runner, kind):
    runner.runtime.open = lambda request: kind(runner.runtime, request, "session-1")
    return runner


def test_cancelling_a_silent_agent_that_will_not_stop_ends_in_time(scripted):
    runner = with_session(scripted(), SilentSession)
    asked = []

    began = time.monotonic()
    result, _ = play(runner, cancelled=lambda: asked.append(1) or len(asked) > 3)

    assert (result.outcome, result.conversation, runner.runtime.closed) == ("cancelled", "session-1", 1)
    assert time.monotonic() - began < 2


def test_the_waits_of_a_cancelled_task_fit_in_five_seconds():
    assert sum((Patience().poll, Patience().result, Patience().close)) < 4


def test_a_runtime_that_breaks_fails_the_task(scripted):
    runner = with_session(scripted(), BreakingSession)

    result, _ = play(runner)

    assert (result.outcome, result.error, runner.runtime.closed) == ("failed", "the runtime crashed", 1)


def test_a_runtime_that_ends_without_a_result_fails_the_task(scripted):
    result, _ = play(with_session(scripted(), LeavingSession))

    assert (result.outcome, result.error) == ("failed", "the agent runtime ended without a result")


def test_a_break_in_the_callers_own_code_is_raised_after_the_session_closes(scripted):
    runner = scripted(Say("Hello."))

    def broken(event):
        raise LookupError("the store is gone")

    with pytest.raises(LookupError, match="the store is gone"):
        runner.run(a_task(), broken, lambda: False)
    assert runner.runtime.closed == 1

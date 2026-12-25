"""What every agent runtime must pass. The `scripted` fixture takes a script and gives a runner that plays it, with
`offered`, the tools the last task's agent could call, and `carried`, the run header of every call that reached the
service."""

from fakes import Call, Fail, Say, Spend, WaitForCancel
from solidus.runs.ports.facade import AgentTask, ModelUsage

SERVICE_TOOLS = frozenset({"read_data", "read_table", "collect_company", "cancel_run"})
SMALL = ModelUsage("small-model", 10, 20, 30, 40)
LARGE = ModelUsage("large-model", 1, 2, 3, 4)


def a_task(**changes):
    return AgentTask(**{
        "run_id": 7, "step": "agent", "agent": "reader", "instructions": "You read figures.", "input": "Read revenue.",
        "tools": ("read_data",), "web_search": False, "tier": "small", "effort": "low", "budget_usd": 2.0,
        "conversation": None, **changes,
    })


def play(runner, task=None, cancelled=lambda: False):
    events = []
    return runner.run(task or a_task(), events.append, cancelled), events


def test_a_finished_task_returns_its_last_text(scripted):
    result, events = play(scripted(Say("Reading."), Call("read_data", '{"table": "metrics"}', "3 rows"), Say("Done.")))

    assert (result.outcome, result.error, result.text) == ("completed", None, "Done.")
    assert [(event.kind, event.tool, event.text, event.failed) for event in events if event.kind != "usage"] == [
        ("text", None, "Reading.", False),
        ("tool_call", "read_data", '{"table": "metrics"}', False),
        ("tool_result", "read_data", "3 rows", False),
        ("text", None, "Done.", False),
    ]


def test_the_agent_gets_only_the_task_tools_and_no_built_in_tool(scripted):
    runner = scripted(Call("read_data"), Call("collect_company"), Call("Read"), Call("Bash"))

    _, events = play(runner)

    assert runner.offered == {"read_data"}
    assert [(event.tool, event.failed) for event in events if event.kind == "tool_result"] == [
        ("read_data", False), ("collect_company", True), ("Read", True), ("Bash", True)]


def test_web_search_is_offered_only_when_the_task_asks(scripted):
    runner = scripted(Call("web_search"))

    play(runner, a_task(web_search=False))
    without = runner.offered
    play(runner, a_task(web_search=True))

    assert (without, runner.offered) == ({"read_data"}, {"read_data", "web_search"})


def test_the_budget_ends_the_run_as_budget_reached(scripted):
    result, _ = play(scripted(Spend(SMALL, 0.3), Spend(SMALL, 0.3), Say("Never said.")), a_task(budget_usd=0.5))

    assert (result.outcome, result.error, result.text) == ("budget_reached", None, "")
    assert (result.usage, result.estimated_usd) == ((ModelUsage("small-model", 20, 40, 60, 80),), 0.6)


def test_cancelling_stops_it(scripted):
    heard = []
    runner = scripted(Spend(SMALL, 0.1), Say("Working."), WaitForCancel(), Say("Never said."))

    result = runner.run(a_task(), heard.append, lambda: any(event.kind == "text" for event in heard))

    assert (result.outcome, result.error) == ("cancelled", None)
    assert [event.text for event in heard if event.kind == "text"] == ["Working."]
    assert (result.usage, result.estimated_usd) == ((SMALL,), 0.1)


def test_a_failure_carries_its_reason(scripted):
    result, _ = play(scripted(Spend(SMALL, 0.1), Fail("the usage limit is reached")))

    assert (result.outcome, result.error) == ("failed", "the usage limit is reached")
    assert result.estimated_usd == 0.1


def test_usage_is_reported_per_model(scripted):
    result, events = play(scripted(Spend(SMALL, 0.1), Spend(LARGE, 0.2), Spend(SMALL, 0.1)))

    assert set(result.usage) == {ModelUsage("small-model", 20, 40, 60, 80), LARGE}
    assert round(result.estimated_usd, 6) == 0.4
    last = [event for event in events if event.kind == "usage"][-1]
    assert (last.usage, last.estimated_usd) == (result.usage, result.estimated_usd)


def test_the_run_and_step_travel_in_the_header(scripted):
    runner = scripted(Call("read_data"), Call("read_data"))

    play(runner, a_task(run_id=41, step="review-2"))

    assert runner.carried == ["41:review-2", "41:review-2"]


def test_the_conversation_key_comes_back(scripted):
    runner = scripted(Say("Hello."))

    first = play(runner)[0].conversation
    continued = play(runner, a_task(conversation=first))[0].conversation
    unknown = play(runner, a_task(conversation="forgotten"))[0]

    assert first and continued == first
    assert unknown.outcome == "completed" and unknown.conversation not in (None, first, "forgotten")

import anyio
import pytest
from mcp import Client
from mcp.server import MCPServer
from starlette.testclient import TestClient

from fakes import operations_with, RecordingOperations, RecordingRunScope, tool_endpoint, tool_server
from fakes.tool_server import RUN_HEADER
from solidus.interfaces.http.facade import build_app, TOOL_PATH
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import FROM_A_RUN, OWNER_ONLY, READS, run_gate, writes
from solidus.kernel.facade import calling_run, RunCaller
from solidus.runs.ports.facade import OutsideRunScope, UnknownRun

WRITES = {
    **dict.fromkeys((
        "collect_company", "collect_documents", "collect_price", "propose_mapping", "declare_not_reported",
        "declare_no_breakdown", "record_text_figure", "propose_breakdown", "save_web_document", "request_load",
        "request_refresh", "set_favourite", "add_peer", "remove_peer", "save_panel", "replace_panel", "remove_panel",
    ), "ticker"),
    **dict.fromkeys((
        "compute_projections", "save_section", "save_judgment", "confirm_judgment", "save_projection_tree",
        "set_projection_values", "settle_projection", "start_run", "define_kpi", "record_kpi_value",
        "read_kpis_by_rule",
    ), "company"),
}
READ_ONLY = {
    "read_statement_as_filed", "read_data", "read_table", "list_companies", "search_companies", "open_company", "job",
    "list_figures", "resolve_figure", "explain_figure", "list_explanations", "company_layout", "panel_data",
    "read_research", "read_research_item", "list_documents", "search_documents", "read_document", "read_projection",
    "read_projection_tracking", "list_projections", "run", "list_runs", "list_run_kinds", "run_events", "list_kpis",
}
OWNERS_OWN = {"arrange_layout", "cancel_run", "continue_run"}
AN_AGENTS_OWN = {"report_findings"}
EXAMPLES = {"string": "OTHER", "integer": 1, "boolean": True, "object": {}, "array": []}


class Tools:
    """The tools over HTTP, called with or without the header of a run."""

    def __init__(self) -> None:
        self.recorded = RecordingOperations()
        self.scope = RecordingRunScope()
        areas = ("collection", "companies", "figures", "explanations", "panels", "research", "projections", "documents", "runs", "kpis")
        self.operations = operations_with(**dict.fromkeys(areas, self.recorded))

    def call(self, name: str, arguments: dict, run: str | None = "7:agent") -> dict:
        app = build_app(self.operations, tool_endpoint=tool_endpoint(self.operations, self.scope))
        headers = {"Accept": "application/json, text/event-stream", **({} if run is None else {RUN_HEADER: run})}
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        with TestClient(app, base_url="http://localhost") as client:
            result = client.post(TOOL_PATH, json=message, headers=headers).json()["result"]
        assert not result.get("isError"), result
        return result["structuredContent"]


@pytest.fixture
def tools() -> Tools:
    return Tools()


def input_schemas() -> dict[str, dict]:
    async def listing():
        async with Client(tool_server(operations_with())) as client:
            return {tool.name: tool.input_schema for tool in (await client.list_tools()).tools}

    return anyio.run(listing)


SCHEMAS = input_schemas()


def arguments_of(name: str) -> dict:
    schema = SCHEMAS[name]
    arguments = {required: EXAMPLES[schema["properties"][required].get("type", "object")]
                 for required in schema.get("required", ())}
    return arguments | ({WRITES[name]: "MINI"} if name in WRITES else {})


def test_every_tool_declares_its_scope():
    assert not set(WRITES) & (READ_ONLY | OWNERS_OWN | AN_AGENTS_OWN)
    assert set(SCHEMAS) == set(WRITES) | READ_ONLY | OWNERS_OWN | AN_AGENTS_OWN
    described = tool_registration(MCPServer("test"), run_gate(RecordingRunScope(), RUN_HEADER))
    with pytest.raises(TypeError, match="scope"):
        described("A tool with no declaration.")


@pytest.mark.parametrize("name", sorted(WRITES))
def test_every_writing_tool_asks_before_it_runs(tools, name):
    seen = []
    tools.scope.while_asked = lambda: seen.append(("asked", list(tools.recorded.calls)))
    tools.recorded.while_running = lambda operation: seen.append((operation, calling_run.get()))

    tools.call(name, arguments_of(name))

    assert tools.scope.asked == [{"run_id": 7, "step": "agent", "company": "MINI"}]
    assert seen == [("asked", []), (name, RunCaller(7, "agent"))]


@pytest.mark.parametrize("name", sorted(READ_ONLY))
def test_a_read_is_not_asked(tools, name):
    tools.scope.refusal = OutsideRunScope("never asked")

    tools.call(name, arguments_of(name))

    assert (tools.scope.asked, [operation for operation, _ in tools.recorded.calls]) == ([], [name])


@pytest.mark.parametrize("refusal", [OutsideRunScope("run 7 works on ACME"), UnknownRun(7)])
def test_a_refused_write_changes_nothing_and_says_why(tools, refusal):
    tools.scope.refusal = refusal

    assert tools.call("collect_company", {"ticker": "MINI"}) == {"error": str(refusal)}
    assert tools.recorded.calls == []


def test_a_call_from_outside_a_run_is_not_asked(tools):
    seen = []
    tools.recorded.while_running = lambda operation: seen.append(calling_run.get())

    tools.call("collect_company", {"ticker": "MINI"}, run=None)

    assert (tools.scope.asked, seen) == ([], [None])


@pytest.mark.parametrize("header", ["", "7", "7:", ":agent", "seven:agent", "0:agent", "-7:agent", "7:a b", "9" * 30 + ":agent"])
@pytest.mark.parametrize("name", ["collect_company", "list_figures"])
def test_a_malformed_header_is_refused(tools, name, header):
    assert tools.call(name, {"ticker": "MINI"}, run=header) == {
        "error": "the X-Research-Run header must be <run id>:<step key>, such as 12:agent"}
    assert (tools.scope.asked, tools.recorded.calls) == ([], [])


def test_an_owner_only_tool_is_refused_inside_a_run():
    calls = []

    def stop_everything() -> dict:
        calls.append("called")
        return {"stopped": True}

    gate = run_gate(RecordingRunScope(), RUN_HEADER)
    inside = gate.call("stop_everything", OWNER_ONLY, {RUN_HEADER: "7:agent"}, {}, stop_everything)

    assert (inside, calls) == ({"error": "stop_everything cannot be called from inside a run"}, [])
    assert gate.call("stop_everything", OWNER_ONLY, None, {}, stop_everything) == {"stopped": True}


@pytest.mark.parametrize("name", sorted(OWNERS_OWN))
def test_no_agent_calls_a_tool_that_is_the_owners(tools, name):
    assert tools.call(name, arguments_of(name)) == {"error": f"{name} cannot be called from inside a run"}
    assert tools.recorded.calls == []


def test_report_findings_outside_a_run_is_refused(tools):
    assert tools.call("report_findings", {"findings": ["Too long."]}, run=None) == {
        "error": "report_findings can only be called by an agent inside a run"}
    assert tools.scope.reported == []


def test_findings_are_reported_for_the_calling_step(tools):
    assert tools.call("report_findings", {"findings": ["Too long."]}, run="7:review.business.0.checker") == {
        "recorded": 1}
    assert tools.scope.reported == [{"run_id": 7, "step": "review.business.0.checker", "findings": ["Too long."]}]
    assert tools.scope.asked == []


def test_a_tool_for_agents_only_is_refused_outside_a_run():
    gate = run_gate(RecordingRunScope(), RUN_HEADER)

    assert gate.call("hand_over", FROM_A_RUN, None, {}, lambda: {"handed": True}) == {
        "error": "hand_over can only be called by an agent inside a run"}


def test_the_calling_run_is_cleared_after_the_call():
    seen = []

    def fails(ticker: str) -> dict:
        seen.append(calling_run.get())
        raise RuntimeError("boom")

    gate = run_gate(RecordingRunScope(), RUN_HEADER)
    result = gate.call("fails", writes("ticker"), {RUN_HEADER: "7:write:2"}, {"ticker": "MINI"}, fails)

    assert result == {"error": "internal error: RuntimeError: boom"}
    assert (seen, calling_run.get()) == ([RunCaller(7, "write:2")], None)


def test_a_scope_naming_a_parameter_the_tool_lacks_is_refused():
    def save(company: str) -> dict:
        return {}

    described = tool_registration(MCPServer("test"), run_gate(RecordingRunScope(), RUN_HEADER))
    with pytest.raises(ValueError, match="save has no parameter ticker"):
        described("Saves.", scope=writes("ticker"))(save)
    described("Saves.", scope=READS)(save)

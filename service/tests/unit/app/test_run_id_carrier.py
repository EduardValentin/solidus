from starlette.testclient import TestClient

from fakes import Call, operations_with, RecordingOperations, RecordingRunScope, tool_endpoint
from fakes.agent_runtime import ScriptedRuntime
from port_contracts.agent_runner import a_task, play
from solidus.agent_runtimes.claude_sdk.facade import ClaudeAgentRunner, RunnerSettings
from solidus.agent_runtimes.claude_sdk.sdk import options_of
from solidus.app.config import run_id_header
from solidus.interfaces.http.facade import build_app
from solidus.interfaces.wire.facade import tool_names
from solidus.kernel.facade import calling_run, RunCaller


def test_a_tool_call_made_the_runners_way_reaches_allow_write(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_RUN_ID_HEADER", "X-Other-Run")
    runtime = ScriptedRuntime(Call("collect_company"), serves=tool_names())
    runner = ClaudeAgentRunner(runtime, RunnerSettings(
        {"small": "model-s"}, tool_names(), "http://localhost/mcp", run_id_header(), tmp_path))
    play(runner, a_task(run_id=41, step="agent", tools=("collect_company",)))
    [server] = options_of(runtime.requests[-1], tmp_path).mcp_servers.values()

    collection, run_scope, callers = RecordingOperations(), RecordingRunScope(), []
    collection.while_running = lambda operation: callers.append(calling_run.get())
    operations = operations_with(collection=collection)
    app = build_app(operations, tool_endpoint=tool_endpoint(operations, run_scope, run_id_header()))
    with TestClient(app, base_url="http://localhost") as client:
        response = client.post(server["url"], headers={
            "Accept": "application/json, text/event-stream", **server["headers"]}, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "collect_company", "arguments": {"ticker": "MINI"}}})

    assert response.json()["result"]["structuredContent"] == {"operation": "collect_company"}
    assert run_scope.asked == [{"run_id": 41, "step": "agent", "company": "MINI"}]
    assert callers == [RunCaller(41, "agent")]

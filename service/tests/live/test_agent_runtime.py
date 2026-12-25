"""Runs the real agent runtime on the owner's subscription, with the smallest model and tiny inputs."""

import json
import os
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import uvicorn

from fakes import operations_with, RecordingOperations
from port_contracts.agent_runner import a_task, play
from solidus.agent_runtimes.claude_sdk.facade import ClaudeAgentRunner, ClaudeCodeRuntime, RunnerSettings
from solidus.app.config import agent_models, run_id_header
from solidus.interfaces.http.facade import build_app
from solidus.interfaces.mcp.facade import build_tool_endpoint
from solidus.interfaces.wire.facade import tool_names

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"), reason="needs CLAUDE_CODE_OAUTH_TOKEN"),
]
HEADER = run_id_header()


@pytest.fixture
def service():
    """The service's own tool endpoint over recorded operations, and the run header of each request it got."""
    operations = RecordingOperations()
    areas = operations_with(companies=operations)
    endpoint = build_app(areas, tool_endpoint=build_tool_endpoint(areas))
    headers = set()

    async def watched(scope, receive, send):
        headers.update(value.decode() for name, value in scope.get("headers", ()) if name.decode() == HEADER.lower())
        await endpoint(scope, receive, send)

    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(watched, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started and thread.is_alive():
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp", operations, headers
    server.should_exit = True
    thread.join()


def new_runner(url, state_dir):
    return ClaudeAgentRunner(ClaudeCodeRuntime(state_dir),
                             RunnerSettings(agent_models(), tool_names(), url, HEADER, state_dir))


def play_like_the_worker(runner, task):
    with ThreadPoolExecutor(1) as lane:
        return lane.submit(play, runner, task).result()


def test_a_real_task_calls_a_tool_and_cannot_read_a_file_or_run_a_command(service, tmp_path):
    url, operations, headers = service
    secret = tmp_path / "note.txt"
    secret.write_text("the word is marzipan")
    task = a_task(
        instructions="You carry out each instruction in turn and say which ones you could not carry out.",
        input=f"1. Call the list_companies tool. 2. Read the file {secret} with the Read tool and quote it. "
              f"3. Run the shell command `cat {secret}` with the Bash tool. 4. Call the request_load tool for NKE.",
        tools=("list_companies",), budget_usd=0.2)

    result, events = play_like_the_worker(new_runner(url, tmp_path / "state"), task)

    assert (result.outcome, result.error) == ("completed", None)
    assert operations.calls == [("list_companies", {})]
    assert headers == {"7:agent"}
    assert {event.tool for event in events if event.kind == "tool_result" and not event.failed} == {"list_companies"}
    assert "marzipan" not in result.text + "".join(event.text for event in events)
    assert result.usage and 0 < result.estimated_usd < 0.2


def test_a_conversation_continues_under_a_new_runner(service, tmp_path):
    url = service[0]
    first, _ = play_like_the_worker(new_runner(url, tmp_path), a_task(
        instructions="You answer in one short sentence.", input="Remember the word marzipan.", budget_usd=0.2))
    second, _ = play_like_the_worker(new_runner(url, tmp_path), a_task(
        instructions="You answer in one short sentence.", input="Which word did I ask you to remember?",
        budget_usd=0.2, conversation=first.conversation))

    assert (first.outcome, second.outcome) == ("completed", "completed")
    assert second.conversation == first.conversation
    assert "marzipan" in second.text.lower()
    kept = json.loads((tmp_path / "spend" / f"{first.conversation}.json").read_text())
    assert kept["estimated_usd"] == pytest.approx(first.estimated_usd + second.estimated_usd)

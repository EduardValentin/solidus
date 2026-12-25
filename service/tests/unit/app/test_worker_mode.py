import json
import threading
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fakes import FakeAgentDefinitions, InMemoryJobQueue, InMemoryRunStore, InMemoryStorage
from solidus.app import runtime
from solidus.app.__main__ import main
from solidus.app.config import PLACEHOLDER_USER_AGENT
from solidus.interfaces.worker.facade import run_worker
from solidus.kernel.facade import Company

COMPOSE_FILE = Path(__file__).parents[4] / "compose.yaml"
TOOL_FILE = COMPOSE_FILE.with_name(".mcp.json")


@pytest.fixture(autouse=True)
def worker_never_runs(monkeypatch):
    def run_worker(*arguments, **options):
        raise AssertionError("the worker ran although its configuration is incomplete")

    monkeypatch.setattr("solidus.interfaces.worker.facade.run_worker", run_worker)
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "stand-in-token")


def test_worker_mode_refuses_to_start_without_a_database_address(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.delenv("RESEARCH_DATABASE_URL", raising=False)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "RESEARCH_DATABASE_URL" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_worker_mode_refuses_to_start_without_a_real_user_agent(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", PLACEHOLDER_USER_AGENT)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "SR_SEC_USER_AGENT" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_the_worker_mode_refuses_a_billed_key(monkeypatch, capsys):
    monkeypatch.delenv("RESEARCH_AGENT_AUTH", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-not-a-real-key")
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "ANTHROPIC_API_KEY is set" in captured.err
    assert "sk-not-a-real-key" not in captured.err
    assert len(captured.err.strip().splitlines()) == 1


@pytest.mark.parametrize("auth, reason", [
    ("subscription", "RESEARCH_AGENT_AUTH is subscription but CLAUDE_CODE_OAUTH_TOKEN is not set; "
                     "create one with claude setup-token"),
    ("api_key", "RESEARCH_AGENT_AUTH is api_key but ANTHROPIC_API_KEY is not set"),
])
def test_a_worker_without_its_credential_is_refused(monkeypatch, capsys, auth, reason):
    monkeypatch.setenv("RESEARCH_AGENT_AUTH", auth)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", f"research-data cannot start: {reason}\n")


def test_a_worker_with_an_unknown_agent_runtime_is_refused(monkeypatch, capsys):
    monkeypatch.setenv("RESEARCH_AGENT_RUNTIME", "other")
    assert main(["worker"]) == 2
    assert capsys.readouterr().err == "research-data cannot start: RESEARCH_AGENT_RUNTIME must be claude_sdk\n"


def test_compose_starts_one_worker_of_the_service_image():
    assert COMPOSE_FILE.read_text().count('command: ["worker"]') == 1


def test_the_tool_file_names_the_server_endpoint():
    servers = json.loads(TOOL_FILE.read_text())["mcpServers"]
    assert list(servers) == ["research-data"]
    server = servers["research-data"]
    assert set(server) == {"type", "url"} and server["type"] == "http"
    assert server["url"].startswith("https://") and server["url"].endswith("/investing-research/mcp")
    assert "localhost" not in server["url"] and "127.0.0.1" not in server["url"]


@pytest.fixture
def queue(monkeypatch) -> InMemoryJobQueue:
    queue = InMemoryJobQueue()
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://nobody@localhost:1/nowhere")
    monkeypatch.setattr(runtime, "build_job_queue", lambda: queue)
    monkeypatch.setattr(runtime, "load_company", lambda context, job, note: None)
    return queue


def test_the_agent_lane_has_a_handler(queue, monkeypatch):
    worked = []
    monkeypatch.setattr(runtime.RunEngine, "execute", lambda execution, job, note: worked.append(job.kind))
    queue.enqueue("agent_run", "ACME", {"run_id": 1})

    _, agents = runtime.build_worker_lanes()

    assert agents.work_next()
    assert (worked, queue.get(1).status) == (["agent_run"], "done")


def test_the_collection_lane_takes_no_agent_run(queue):
    queue.enqueue("agent_run", "ACME", {"run_id": 1})

    collection, _ = runtime.build_worker_lanes()

    assert not collection.work_next()


def test_a_restarted_worker_fails_the_run_it_was_working(queue, monkeypatch):
    runs = InMemoryRunStore()
    monkeypatch.setattr(runtime, "build_run_store", lambda: runs)
    run = runs.create("single_agent", "ACME", {}, 2.0)
    job = queue.enqueue("agent_run", "ACME", {"run_id": run.id})
    queue.claim(("agent_run",))
    runs.start(run.id)

    # The worker recovers through its first lane only
    runtime.build_worker_lanes()[0].recover_interrupted()

    for ended in (queue.get(job.id), runs.get(run.id)):
        assert (ended.status, ended.error) == ("failed", "interrupted by a restart")


def test_a_load_job_is_worked_while_a_run_works(queue, monkeypatch):
    working, release, stop = threading.Event(), threading.Event(), threading.Event()

    def block(execution, job, note):
        working.set()
        release.wait(10)

    monkeypatch.setattr(runtime.RunEngine, "execute", block)
    lanes = runtime.build_worker_lanes()
    queue.enqueue("agent_run", "ACME", {"run_id": 1})
    worker = threading.Thread(target=run_worker, args=(lanes, stop))
    worker.start()
    try:
        assert working.wait(5)
        load = queue.enqueue("load_company", "ACME", {})
        deadline = time.monotonic() + 5
        while queue.get(load.id).status != "done" and time.monotonic() < deadline:
            time.sleep(0.01)
        assert (queue.get(load.id).status, queue.get(1).status) == ("done", "running")
    finally:
        release.set()
        stop.set()
        worker.join(5)


def test_closing_gaps_passes_over_a_peer_that_is_not_loaded():
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        for number, ticker in enumerate(("ACME", "BETA", "GAMA")):
            store.register_company(Company(ticker, f"000000000{number}", ticker, "1231"))
        for ticker in ("ACME", "BETA"):
            store.mark_loaded(ticker, datetime.now(UTC))
        for peer in ("BETA", "GAMA"):
            store.link_peer("ACME", peer)

    plan = runtime.build_run_plans(FakeAgentDefinitions(), storage)["close_gaps"]

    assert [step.key for step in plan.steps({"company": "ACME"}, {})] == [
        "collect.ACME", "collect.BETA", "summary"]

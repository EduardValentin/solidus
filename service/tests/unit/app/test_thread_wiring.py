from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from port_contracts.projection_store import ALL_CASES, LATER, projection, save
from fakes import InMemoryJobQueue, InMemoryProjectionStore, InMemoryRunStore, InMemoryStorage, InMemoryThreadStore, Say
from fakes.agent_runtime import ScriptedRuntime
from solidus.agent_runtimes.claude_sdk.facade import ClaudeAgentRunner, RunnerSettings
from solidus.agent_runtimes.definition_files.facade import DefinitionFiles
from solidus.app.runtime import build_thread_service, reply_header, started_runs
from solidus.interfaces.wire.facade import tool_names
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import Company, LineItemValue
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import SingleAgentPlan
from solidus.runs.usecases.facade import RunPorts, RunService
from solidus.threads.ports.facade import ThreadRefused
from solidus.threads.usecases.facade import ThreadService

SERVICE_AGENTS = Path(__file__).parents[3] / "agents"

ENTRY = {"ticker": "NKE", "name": "NIKE, Inc.", "depth": "researched", "loaded_at": "2026-12-01T10:00:00+00:00",
         "refreshed_at": "2026-12-20T10:00:00+00:00"}


class Companies:
    def __init__(self, *entries: dict) -> None:
        self.entries = list(entries)

    def list_companies(self) -> list[dict]:
        return self.entries


class Research:
    """Answers two items a page, as `read_research` pages."""

    def __init__(self, *items: dict) -> None:
        self.items = list(items)
        self.asked: list[bool] = []

    def read_research(self, *, company: str, include_text: bool, limit: int, offset: int) -> dict:
        self.asked.append(include_text)
        return {"latest": None, "items": self.items[offset:offset + 2], "more": max(len(self.items) - offset - 2, 0)}


def item(name: str, state: str = "passed") -> dict:
    return {"item": name, "state": state, "needs_renewal": False}


def test_the_header_reads_every_page_of_the_research_without_its_text():
    research = Research(item("section:business"), item("section:risks", "missing"), item("section:strategy"))

    header = reply_header(Companies(ENTRY), research, "NKE")

    assert header == ("Company: NKE (NIKE, Inc.). Depth: researched. Data collected: 2026-12-20.\n"
                      "Research items:\nsection:business passed\nsection:strategy passed")
    assert research.asked == [False, False]


def test_a_company_that_is_not_loaded_has_no_header():
    research = Research()

    assert reply_header(Companies(), research, "NKE") is None
    assert reply_header(Companies({**ENTRY, "loaded_at": None, "depth": None}), research, "NKE") is None
    assert research.asked == []


def test_a_started_run_is_named_by_its_id_kind_and_status():
    class Run:
        id, kind = 8, "research"

    class Store:
        def started_by(self, run_id: int) -> list:
            return [Run()] if run_id == 7 else []

    class Runs:
        def run(self, *, run_id: int) -> dict:
            return {"status_label": "waiting"}

    assert started_runs(Store(), Runs(), 7) == [{"run_id": 8, "kind": "research", "status_label": "waiting"}]


@pytest.fixture
def run_store() -> InMemoryRunStore:
    return InMemoryRunStore()


@pytest.fixture
def projections():
    return InMemoryProjectionStore()


@pytest.fixture
def jobs():
    return InMemoryJobQueue()


@pytest.fixture
def threads(run_store, projections, jobs) -> ThreadService:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        for ticker in ("NKE", "LULU"):
            store.register_company(Company(ticker, "0000000002", ticker, "0531"))
        store.mark_loaded("NKE", datetime(2026, 12, 25, tzinfo=UTC))
        store.replace_values("NKE", [
            LineItemValue("net_income", "FY", 2026, None, date(2026, 5, 31), 120.0, "resolved", None, ""),
            LineItemValue("revenue", "Q", 2026, 1, date(2025, 8, 31), 222.0, "resolved", None, "")])
    plan = SingleAgentPlan(DefinitionFiles(SERVICE_AGENTS, tool_names()))
    runs = RunService(RunPorts(run_store, storage, jobs, (plan,), 50, "subscription"))
    return build_thread_service(InMemoryThreadStore(), storage, Companies(ENTRY), Research(), run_store, runs, projections)


def test_a_sent_message_starts_a_run_of_the_assistant_within_one_dollar(threads, run_store):
    sent = threads.send_message(company="NKE", text="What was revenue?")

    run = run_store.get(sent["run_id"])
    assert (run.kind, run.company, run.request["agent"], run.budget_usd) == (
        "single_agent", "NKE", "company-assistant", 1)
    assert run.request["input"].startswith("Company: NKE (NIKE, Inc.).")
    assert run.request["input"].endswith("What was revenue?")


def test_a_second_message_is_refused_until_the_reply_has_ended(threads, run_store):
    first = threads.send_message(company="NKE", text="What was revenue?")["run_id"]

    with pytest.raises(ThreadRefused) as refused:
        threads.send_message(company="NKE", text="And the margin?")

    assert refused.value.reasons == (
        f"a reply is still being written for NKE; read it with thread, or cancel run {first}",)
    assert threads.thread(company="NKE")["working"]["run_id"] == first
    run_store.finish(first, "completed", None, "An answer.", None)
    assert threads.send_message(company="NKE", text="And the margin?")["run_id"] != first


@pytest.mark.parametrize("ticker", ["LULU", "DECK"])
def test_the_history_of_a_company_that_is_not_loaded_is_refused(threads, ticker):
    with pytest.raises(ThreadRefused, match=f"{ticker} is not loaded; load it with request_load first"):
        threads.thread(company=ticker)


def test_projection_question_requires_a_saved_projection(threads):
    with pytest.raises(ThreadRefused, match="no stored projection"):
        threads.send_message(company="NKE", text="Settle it", scope="projection")

    assert threads.thread(company="NKE", scope="projection")["groups"] == []


def test_projection_follow_up_and_retry_use_current_projection_and_only_their_own_history(
    threads, projections, run_store,
):
    save(projections, projection("NKE", cases=ALL_CASES))
    general = threads.send_message(company="NKE", text="Unrelated question")
    run_store.finish(general["run_id"], "completed", None, "Unrelated answer", None)
    first = threads.send_message(company="NKE", text="Why this margin?", scope="projection")
    run_store.finish(first["run_id"], "completed", None, "A new plant.", "projection-session")
    save(projections, projection("NKE", changed_at=LATER))

    follow = threads.send_message(company="NKE", text="Which year?", follow_up_to=first["question_id"])
    run_store.finish(follow["run_id"], "failed", "error", None, None)
    retry = threads.retry_message(company="NKE", message_id=follow["message"]["id"])

    original = run_store.get(first["run_id"]).request
    assert original["agent"] == "projection-assistant"
    assert "Stored base inputs FY2026: revenue 900.0 USD" in original["input"]
    assert "Financial statements FY2026 (USD): Net income 120.0" in original["input"]
    assert "222.0" not in original["input"]
    assert "bull" in original["input"] and "bear" in original["input"]
    continuation = run_store.get(follow["run_id"]).request
    assert continuation["conversation"] == "projection-session"
    assert LATER.isoformat() in continuation["resume_input"]
    assert "A new plant." not in continuation["resume_input"]
    assert "conversation" not in run_store.get(retry["run_id"]).request
    for sent in (follow, retry):
        request = run_store.get(sent["run_id"]).request
        assert request["agent"] == "projection-assistant"
        assert LATER.isoformat() in request["input"]
        assert "A new plant." in request["input"] and "Unrelated" not in request["input"]
        assert request["input"].endswith("Which year?")


@pytest.mark.parametrize("available", [True, False])
def test_follow_up_resumes_only_its_question_or_recovers_history_at_execution(
    threads, jobs, run_store, projections, tmp_path, available,
):
    definitions = DefinitionFiles(SERVICE_AGENTS, tool_names())
    runtime = ScriptedRuntime(Say("First answer."))
    settings = RunnerSettings({"medium": "test"}, frozenset(tool_names()), "http://tools.example", "Run", tmp_path)
    engine = RunEngine(EnginePorts(run_store, ClaudeAgentRunner(runtime, settings), definitions, 1),
                       {"single_agent": SingleAgentPlan(definitions)})
    worker = JobRunner(jobs, ("agent_run",), {"agent_run": engine.execute})
    first = threads.send_message(company="NKE", text="Original question?")
    worker.work_next()
    session = run_store.get(first["run_id"]).conversation
    runtime.script = (Say("Other answer."),)
    threads.send_message(company="NKE", text="Other question?")
    worker.work_next()
    save(projections, projection("NKE"))
    threads.send_message(company="NKE", text="Projection question?", scope="projection")
    worker.work_next()

    follow = threads.send_message(company="NKE", text="And last year?", follow_up_to=first["question_id"])
    if not available:
        del runtime.totals[session]
    worker.work_next()

    threads.send_message(company="NKE", text="What changed?", follow_up_to=first["question_id"])
    worker.work_next()

    original, other, projection_turn, continued, next_turn = runtime.requests
    assert session and original.conversation is other.conversation is projection_turn.conversation is None
    assert continued.conversation == (session if available else None)
    assert ("Original question?" in continued.prompt) is not available
    assert ("First answer." in continued.prompt) is not available
    assert "Other answer." not in continued.prompt and "Projection question?" not in continued.prompt
    assert continued.prompt.endswith("The owner now writes:\nAnd last year?")
    assert continued.server.headers == (("Run", f"{follow['run_id']}:agent"),)
    completed = run_store.get(follow["run_id"])
    assert completed.status == "completed"
    assert (completed.conversation == session) is available
    assert completed.conversation and next_turn.conversation == completed.conversation
    assert "And last year?" not in next_turn.prompt


def test_replacing_an_older_answer_invalidates_a_later_session(threads, run_store):
    first = threads.send_message(company="NKE", text="First?")
    run_store.finish(first["run_id"], "completed", None, "First.", "one")
    older = threads.send_message(company="NKE", text="Second?", follow_up_to=first["question_id"])
    run_store.finish(older["run_id"], "failed", "error", None, None)
    later = threads.send_message(company="NKE", text="Third?", follow_up_to=first["question_id"])
    run_store.finish(later["run_id"], "completed", None, "Third.", "two")
    retry = threads.retry_message(company="NKE", message_id=older["message"]["id"])
    run_store.finish(retry["run_id"], "completed", None, "Recovered answer.", "three")

    follow = threads.send_message(company="NKE", text="Fourth?", follow_up_to=first["question_id"])

    request = run_store.get(follow["run_id"]).request
    assert "conversation" not in request
    assert "Recovered answer." in request["input"] and "Third." in request["input"]

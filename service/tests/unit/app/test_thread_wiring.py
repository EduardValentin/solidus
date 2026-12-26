from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fakes import InMemoryJobQueue, InMemoryRunStore, InMemoryStorage, InMemoryThreadStore
from solidus.agent_runtimes.definition_files.facade import DefinitionFiles
from solidus.app.runtime import build_thread_service, reply_header, started_runs
from solidus.interfaces.wire.facade import tool_names
from solidus.kernel.facade import Company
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
def threads(run_store) -> ThreadService:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        for ticker in ("NKE", "LULU"):
            store.register_company(Company(ticker, "0000000002", ticker, "0531"))
        store.mark_loaded("NKE", datetime(2026, 12, 25, tzinfo=UTC))
    plan = SingleAgentPlan(DefinitionFiles(SERVICE_AGENTS, tool_names()))
    runs = RunService(RunPorts(run_store, storage, InMemoryJobQueue(), (plan,), 50, "subscription"))
    return build_thread_service(InMemoryThreadStore(), storage, Companies(ENTRY), Research(), run_store, runs)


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

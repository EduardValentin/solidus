from collections import Counter
from contextlib import closing
from datetime import UTC, datetime

import pytest

from fakes import FakeAgentDefinitions, InMemoryJobQueue, InMemoryRunStore, InMemoryStorage, InMemoryThreadStore
from solidus.kernel.facade import Company
from solidus.run_plans.plans.facade import SingleAgentPlan
from solidus.runs.ports.facade import AgentDefinition
from solidus.runs.usecases.facade import RunPorts, RunService
from solidus.threads.usecases.facade import ThreadPorts, ThreadService

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
ASSISTANT = AgentDefinition("company-assistant", "Answers.", "You answer.", (), "medium", "medium", False)


class World:
    """The history over the real run service, with the owner's worker played by `end`."""

    def __init__(self) -> None:
        self.store = InMemoryThreadStore()
        self.runs = InMemoryRunStore()
        self.loaded = {"NKE", "LULU"}
        self.runs_read: Counter[int] = Counter()
        storage = InMemoryStorage()
        for ticker in self.loaded:
            with closing(storage.open()) as store:
                store.register_company(Company(ticker, "0000000002", ticker, "0531"))
                store.mark_loaded(ticker, NOW)
        self.run_service = RunService(RunPorts(self.runs, storage, InMemoryJobQueue(),
                                               (SingleAgentPlan(FakeAgentDefinitions(ASSISTANT)),), 50, "subscription"))
        self.ports = ThreadPorts(
            self.store, self.start_reply, self.run_of, self.runs_started_by, self.active_runs,
            lambda company: f"Company: {company}" if company in self.loaded else None,
            lambda company: company in self.loaded)
        self.service = ThreadService(self.ports)

    def start_reply(self, company: str, text: str, scope: str, resume) -> dict:
        return self.run_service.start_run(kind="single_agent", company=company, budget_usd=1,
                                          request={"agent": "company-assistant", "input": text})

    def run_of(self, run_id: int) -> dict:
        self.runs_read[run_id] += 1
        return self.run_service.run(run_id=run_id)

    def active_runs(self, company: str) -> set[int]:
        return {run.id for run in self.runs.list(company, "single_agent", True, 100, 0)[0]}

    def runs_started_by(self, run_id: int) -> list[dict]:
        return [{"run_id": run.id, "kind": run.kind,
                 "status_label": self.run_service.run(run_id=run.id)["status_label"]}
                for run in self.runs.started_by(run_id)]

    def send(self, text: str, follow_up_to: int | None = None, company: str = "NKE") -> dict:
        return self.service.send_message(company=company, text=text, follow_up_to=follow_up_to)

    def end(self, sent: dict, result: str | None = "An answer.", status: str = "completed",
            error: str | None = None) -> None:
        self.runs.finish(sent["run_id"], status, error, result, None)

    def ask(self, text: str, reply: str | None = "An answer.", follow_up_to: int | None = None,
            status: str = "completed", company: str = "NKE") -> int:
        """Sends a message and ends its reply; the message's id."""
        sent = self.send(text, follow_up_to, company)
        self.end(sent, reply, status)
        return sent["message"]["id"]

    def input_of(self, sent: dict) -> str:
        return self.runs.get(sent["run_id"]).request["input"]


@pytest.fixture
def world() -> World:
    return World()

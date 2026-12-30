"""The company assistant played by a script, over the real history, run service and tool server."""

import json
from dataclasses import dataclass
from pathlib import Path

from starlette.testclient import TestClient

from fakes.company_store import InMemoryStorage
from fakes.job_queue import InMemoryJobQueue
from fakes.runs import AgentAction, Call, FakeAgentRunner, InMemoryRunStore
from fakes.threads import InMemoryThreadStore
from fakes.tool_server import RUN_HEADER, tool_endpoint
from solidus.agent_runtimes.definition_files.facade import DefinitionFiles
from solidus.interfaces.http.facade import build_app, TOOL_PATH
from solidus.interfaces.wire.facade import Operations, tool_names
from solidus.jobs.usecases.facade import JobRunner
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import SingleAgentPlan
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService
from solidus.threads.usecases.facade import ThreadPorts, ThreadService

AGENTS = Path(__file__).parents[2] / "agents"


def tool(called: str, /, **arguments) -> Call:
    return Call(called, json.dumps(arguments))


@dataclass(frozen=True)
class ScriptedReply:
    message_id: int
    input: str
    answers: list[tuple[str, dict]]


class ScriptedAssistant:
    def __init__(self, storage: InMemoryStorage, operations: Operations) -> None:
        self.runs = InMemoryRunStore()
        self._storage, self._operations = storage, operations
        self._jobs = InMemoryJobQueue()
        self._definitions = DefinitionFiles(AGENTS, tool_names())
        self._run_service = RunService(RunPorts(
            self.runs, storage, self._jobs, (SingleAgentPlan(self._definitions),), 50, "subscription"))
        self._threads = ThreadService(ThreadPorts(
            InMemoryThreadStore(), self._start_reply, lambda run_id: self._run_service.run(run_id=run_id),
            lambda run_id: [], lambda company: set(), lambda company: f"Company: {company}", lambda company: True))

    def reply(self, text: str, *script: AgentAction, follow_up_to: int | None = None,
              scope: str | None = None) -> ScriptedReply:
        """Sends a message about NKE and works its run with the script; `answers` pairs each tool with its answer."""
        runner = FakeAgentRunner(*script, call_tool=self._call_tool)
        engine = RunEngine(EnginePorts(self.runs, runner, self._definitions, 1),
                           {SingleAgentPlan.kind: SingleAgentPlan(self._definitions)})
        sent = self._threads.send_message(company="NKE", text=text, follow_up_to=follow_up_to, scope=scope)
        run_id = sent["run_id"]
        JobRunner(self._jobs, ("agent_run",), {"agent_run": engine.execute}).work_next()
        run = self._run_service.run(run_id=run_id)
        assert run["status"] == "completed", run["error"]
        events, _ = self.runs.events(run_id, 0, 1000)
        answers = [(event.payload["tool"], json.loads(event.payload["text"]))
                   for event in events if event.kind == "tool_result"]
        return ScriptedReply(sent["message"]["id"], self.runs.get(run_id).request["input"], answers)

    def _start_reply(self, company: str, text: str, scope: str, resume) -> dict:
        return self._run_service.start_run(kind=SingleAgentPlan.kind, company=company, budget_usd=1,
                                           request={"agent": f"{scope}-assistant", "input": text})

    def _call_tool(self, task, name: str, arguments: dict) -> dict:
        endpoint = tool_endpoint(self._operations, RunScope(self.runs, self._storage))
        headers = {"Accept": "application/json, text/event-stream", RUN_HEADER: f"{task.run_id}:{task.step}"}
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        with TestClient(build_app(self._operations, tool_endpoint=endpoint), base_url="http://localhost") as client:
            result = client.post(TOOL_PATH, json=message, headers=headers).json()["result"]
        assert not result.get("isError"), result
        return result["structuredContent"]

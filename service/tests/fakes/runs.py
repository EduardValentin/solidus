from __future__ import annotations

import threading
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from itertools import count
from typing import get_args

from solidus.runs.ports.facade import (
    ACTIVE_STATUSES,
    AgentDefinition,
    ModelUsage,
    Run,
    RunEvent,
    RunStatus,
    UnknownAgent,
    UnknownRun,
)


ANY_STATUS = get_args(RunStatus)


class InMemoryRunStore:
    def __init__(self) -> None:
        self._ids = count(1)
        self._runs: dict[int, Run] = {}
        self._events: dict[int, list[RunEvent]] = {}
        self._lock = threading.Lock()

    def create(self, kind: str, company: str, request: Mapping[str, object], budget_usd: float) -> Run:
        with self._lock:
            run = Run(next(self._ids), kind, company, deepcopy(dict(request)), "queued", None, None, None,
                      budget_usd, 0.0, (), False, None, datetime.now(UTC), None, None)
            self._runs[run.id] = run
            self._events[run.id] = []
            return run

    def attach_job(self, run_id: int, job_id: int) -> None:
        self._change(run_id, ANY_STATUS, job_id=job_id)

    def get(self, run_id: int) -> Run | None:
        return self._runs.get(run_id)

    def list(self, company: str | None, kind: str | None, active: bool, limit: int,
             offset: int) -> tuple[list[Run], int]:
        matching = [run for _, run in sorted(self._runs.items(), reverse=True)
                    if company in (None, run.company) and kind in (None, run.kind)
                    and (not active or run.status in ACTIVE_STATUSES)]
        page = matching[offset:offset + limit]
        return page, max(len(matching) - offset - len(page), 0)

    def start(self, run_id: int) -> None:
        self._change(run_id, ("queued",), status="running", started_at=datetime.now(UTC))

    def finish(self, run_id: int, status: RunStatus, error: str | None, result: str | None,
               conversation: str | None) -> None:
        self._change(run_id, ACTIVE_STATUSES, status=status, error=error, result=result, conversation=conversation,
                     finished_at=datetime.now(UTC))

    def set_usage(self, run_id: int, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        self._change(run_id, ANY_STATUS,
                     usage=tuple(usage), estimated_usd=estimated_usd)

    def request_cancel(self, run_id: int) -> None:
        self._change(run_id, ACTIVE_STATUSES, cancel_requested=True)

    def add_event(self, run_id: int, step: str | None, kind: str, payload: Mapping[str, object]) -> RunEvent:
        with self._lock:
            if run_id not in self._runs:
                raise UnknownRun(run_id)
            events = self._events[run_id]
            event = RunEvent(run_id, len(events) + 1, datetime.now(UTC), step, kind, deepcopy(dict(payload)))
            events.append(event)
            return event

    def events(self, run_id: int, after: int, limit: int) -> tuple[list[RunEvent], int]:
        later = [event for event in self._events.get(run_id, []) if event.seq > after]
        return later[:limit], max(len(later) - limit, 0)

    def _change(self, run_id: int, statuses: Sequence[str], **changes) -> None:
        with self._lock:
            run = self._runs.get(run_id)
            if run is not None and run.status in statuses:
                self._runs[run_id] = replace(run, **changes)


class FakeAgentDefinitions:
    def __init__(self, *definitions: AgentDefinition) -> None:
        self._definitions = {definition.name: definition for definition in definitions}

    def get(self, name: str) -> AgentDefinition:
        if name not in self._definitions:
            raise UnknownAgent(name, self.names())
        return self._definitions[name]

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._definitions))

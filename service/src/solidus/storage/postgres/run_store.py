from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, fields

from psycopg import Cursor
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from solidus.runs.ports.facade import (
    ACTIVE_STATUSES,
    CONTINUABLE_STATUSES,
    ModelUsage,
    Run,
    RunEvent,
    RunStatus,
    RunStep,
    UnknownRun,
    UsageRow,
)
from solidus.storage.postgres.connection import ConnectionSource

ACTIVE = ", ".join(f"'{status}'" for status in ACTIVE_STATUSES)
CONTINUABLE = ", ".join(f"'{status}'" for status in CONTINUABLE_STATUSES)
INSERT_RUN = "INSERT INTO run (kind, company, request, budget_usd, started_by) VALUES (%s, %s, %s, %s, %s) RETURNING *"
RUNS_STARTED_BY = "SELECT * FROM run WHERE started_by = %s ORDER BY id"
ATTACH_JOB = "UPDATE run SET job_id = %s WHERE id = %s"
RUN_BY_ID = "SELECT * FROM run WHERE id = %s"
LIST_RUNS = ("SELECT *, count(*) OVER () AS matching FROM run "
             "WHERE (%(company)s::text IS NULL OR company = %(company)s) "
             "AND (%(kind)s::text IS NULL OR kind = %(kind)s) "
             f"AND (NOT %(active)s OR status IN ({ACTIVE})) "
             "ORDER BY id DESC LIMIT %(limit)s OFFSET %(offset)s")
USAGE_ROWS = ("SELECT id AS run_id, kind, request ->> 'agent' AS agent, company, status, usage, estimated_usd, "
              "created_at, started_at, finished_at FROM run "
              "WHERE (%(company)s::text IS NULL OR company = %(company)s) ORDER BY id DESC")
START_RUN = "UPDATE run SET status = 'running', started_at = now() WHERE id = %s AND status = 'queued'"
FINISH_RUN = ("UPDATE run SET status = %s, error = %s, result = %s, conversation = %s, finished_at = now() "
              "WHERE id = %s")
SET_USAGE = "UPDATE run SET usage = %s, estimated_usd = %s WHERE id = %s"
REQUEST_CANCEL = f"UPDATE run SET cancel_requested = true WHERE id = %s AND status IN ({ACTIVE})"
LOCK_RUN = "SELECT id FROM run WHERE id = %s FOR UPDATE"
LOCK_ACTIVE_RUN = f"SELECT id FROM run WHERE id = %s AND status IN ({ACTIVE}) FOR UPDATE"
INSERT_EVENT = ("INSERT INTO run_event (run_id, seq, step, kind, payload) "
                "SELECT %(run_id)s, coalesce(max(seq), 0) + 1, %(step)s, %(kind)s, %(payload)s "
                "FROM run_event WHERE run_id = %(run_id)s RETURNING *")
EVENTS_AFTER = ("SELECT *, count(*) OVER () AS matching FROM run_event WHERE run_id = %s AND seq > %s "
                "ORDER BY seq LIMIT %s")
STEP_COLUMNS = tuple(field.name for field in fields(RunStep))
INSERT_STEP = (f"INSERT INTO run_step ({', '.join(STEP_COLUMNS)}) "
               f"VALUES ({', '.join(f'%({column})s' for column in STEP_COLUMNS)}) ON CONFLICT (run_id, key) DO NOTHING")
START_STEP = ("UPDATE run_step SET status = 'running', attempts = attempts + 1, outcome = NULL, error = NULL, "
              "text = NULL, findings = '[]', reported = false, started_at = now(), finished_at = NULL "
              "WHERE run_id = %s AND key = %s")
FINISH_STEP = ("UPDATE run_step SET status = %s, outcome = %s, error = %s, text = %s, conversation = %s, "
               "usage = %s, estimated_usd = %s, finished_at = now() WHERE run_id = %s AND key = %s")
SET_STEP_USAGE = "UPDATE run_step SET usage = %s, estimated_usd = %s WHERE run_id = %s AND key = %s"
SET_FINDINGS = "UPDATE run_step SET findings = %s, reported = true WHERE run_id = %s AND key = %s"
STEPS_OF_RUN = "SELECT * FROM run_step WHERE run_id = %s ORDER BY position, key"
FAIL_RUNNING_STEPS = ("UPDATE run_step SET status = 'failed', error = %s, finished_at = now() "
                      "WHERE run_id = %s AND status = 'running'")
REOPEN_RUN = ("UPDATE run SET status = 'queued', budget_usd = %s, error = NULL, result = NULL, conversation = NULL, "
              "cancel_requested = false, finished_at = NULL "
              f"WHERE id = %s AND status IN ({CONTINUABLE})")


def _usage(stored: list[dict]) -> tuple[ModelUsage, ...]:
    return tuple(ModelUsage(**each) for each in stored)


def _usage_json(usage: Sequence[ModelUsage]) -> Jsonb:
    return Jsonb([asdict(each) for each in usage])


def _run(row: dict) -> Run:
    row.pop("matching", None)
    return Run(**{**row, "usage": _usage(row["usage"])})


def _step(row: dict) -> RunStep:
    return RunStep(**{**row, "findings": tuple(row["findings"]), "usage": _usage(row["usage"])})


def _step_row(run_id: int, step: RunStep) -> dict:
    return {**asdict(step), "run_id": run_id, "findings": Jsonb(list(step.findings)), "usage": _usage_json(step.usage)}


def _event(row: dict) -> RunEvent:
    row.pop("matching", None)
    return RunEvent(**row)


class PostgresRunStore:
    def __init__(self, connections: ConnectionSource) -> None:
        self._connections = connections

    @contextmanager
    def _cursor(self) -> Iterator[Cursor[dict]]:
        connection = self._connections.checkout()
        try:
            with connection.cursor(row_factory=dict_row) as cursor:
                yield cursor
        finally:
            self._connections.give_back(connection)

    def _execute(self, query: str, parameters: tuple) -> None:
        with self._cursor() as cursor:
            cursor.execute(query, parameters)

    def create(self, kind: str, company: str, request: Mapping[str, object], budget_usd: float,
               started_by: int | None = None) -> Run:
        parameters = (kind, company, Jsonb(dict(request)), budget_usd, started_by)
        with self._cursor() as cursor:
            return _run(cursor.execute(INSERT_RUN, parameters).fetchone())

    def started_by(self, run_id: int) -> list[Run]:
        with self._cursor() as cursor:
            return [_run(row) for row in cursor.execute(RUNS_STARTED_BY, (run_id,)).fetchall()]

    def attach_job(self, run_id: int, job_id: int) -> None:
        self._execute(ATTACH_JOB, (job_id, run_id))

    def get(self, run_id: int) -> Run | None:
        with self._cursor() as cursor:
            row = cursor.execute(RUN_BY_ID, (run_id,)).fetchone()
        return None if row is None else _run(row)

    def list(self, company: str | None, kind: str | None, active: bool, limit: int,
             offset: int) -> tuple[list[Run], int]:
        with self._cursor() as cursor:
            rows = cursor.execute(LIST_RUNS, {
                "company": company, "kind": kind, "active": active, "limit": limit, "offset": offset}).fetchall()
        more = rows[0]["matching"] - offset - len(rows) if rows else 0
        return [_run(row) for row in rows], more

    def usage_rows(self, company: str | None) -> list[UsageRow]:
        with self._cursor() as cursor:
            rows = cursor.execute(USAGE_ROWS, {"company": company}).fetchall()
        return [UsageRow(**{**row, "usage": _usage(row["usage"])}) for row in rows]

    def start(self, run_id: int) -> None:
        self._execute(START_RUN, (run_id,))

    def finish(self, run_id: int, status: RunStatus, error: str | None, result: str | None,
               conversation: str | None) -> None:
        with self._cursor() as cursor, cursor.connection.transaction():
            # The lock is taken only on a run still active, so of two that end it the second finds nothing
            if cursor.execute(LOCK_ACTIVE_RUN, (run_id,)).fetchone() is None:
                return
            cursor.execute(INSERT_EVENT, {"run_id": run_id, "step": None, "kind": "run_finished",
                                          "payload": Jsonb({"outcome": status, "error": error})})
            cursor.execute(FINISH_RUN, (status, error, result, conversation, run_id))

    def set_usage(self, run_id: int, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        self._execute(SET_USAGE, (_usage_json(usage), estimated_usd, run_id))

    def request_cancel(self, run_id: int) -> None:
        self._execute(REQUEST_CANCEL, (run_id,))

    def add_event(self, run_id: int, step: str | None, kind: str, payload: Mapping[str, object]) -> RunEvent:
        with self._cursor() as cursor, cursor.connection.transaction():
            if cursor.execute(LOCK_RUN, (run_id,)).fetchone() is None:
                raise UnknownRun(run_id)
            return _event(cursor.execute(INSERT_EVENT, {
                "run_id": run_id, "step": step, "kind": kind, "payload": Jsonb(dict(payload))}).fetchone())

    def events(self, run_id: int, after: int, limit: int) -> tuple[list[RunEvent], int]:
        with self._cursor() as cursor:
            rows = cursor.execute(EVENTS_AFTER, (run_id, after, limit)).fetchall()
        more = rows[0]["matching"] - len(rows) if rows else 0
        return [_event(row) for row in rows], more

    def add_steps(self, run_id: int, steps: Sequence[RunStep]) -> None:
        with self._cursor() as cursor, cursor.connection.transaction():
            cursor.executemany(INSERT_STEP, [_step_row(run_id, step) for step in steps])

    def start_step(self, run_id: int, key: str) -> None:
        self._execute(START_STEP, (run_id, key))

    def finish_step(self, run_id: int, key: str, finished: RunStep) -> None:
        self._execute(FINISH_STEP, (finished.status, finished.outcome, finished.error, finished.text,
                                    finished.conversation, _usage_json(finished.usage), finished.estimated_usd,
                                    run_id, key))

    def set_step_usage(self, run_id: int, key: str, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        self._execute(SET_STEP_USAGE, (_usage_json(usage), estimated_usd, run_id, key))

    def set_findings(self, run_id: int, key: str, findings: Sequence[str]) -> None:
        self._execute(SET_FINDINGS, (Jsonb(list(findings)), run_id, key))

    def steps(self, run_id: int) -> list[RunStep]:
        with self._cursor() as cursor:
            return [_step(row) for row in cursor.execute(STEPS_OF_RUN, (run_id,)).fetchall()]

    def fail_running_steps(self, run_id: int, error: str) -> None:
        self._execute(FAIL_RUNNING_STEPS, (error, run_id))

    def reopen(self, run_id: int, budget_usd: float) -> None:
        self._execute(REOPEN_RUN, (budget_usd, run_id))

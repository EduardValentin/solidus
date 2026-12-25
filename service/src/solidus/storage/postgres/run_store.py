from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict

from psycopg import Cursor
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from solidus.runs.ports.facade import ACTIVE_STATUSES, ModelUsage, Run, RunEvent, RunStatus, UnknownRun, UsageRow
from solidus.storage.postgres.connection import ConnectionSource

ACTIVE = ", ".join(f"'{status}'" for status in ACTIVE_STATUSES)
INSERT_RUN = "INSERT INTO run (kind, company, request, budget_usd) VALUES (%s, %s, %s, %s) RETURNING *"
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
              f"WHERE id = %s AND status IN ({ACTIVE})")
SET_USAGE = "UPDATE run SET usage = %s, estimated_usd = %s WHERE id = %s"
REQUEST_CANCEL = f"UPDATE run SET cancel_requested = true WHERE id = %s AND status IN ({ACTIVE})"
LOCK_RUN = "SELECT id FROM run WHERE id = %s FOR UPDATE"
INSERT_EVENT = ("INSERT INTO run_event (run_id, seq, step, kind, payload) "
                "SELECT %(run_id)s, coalesce(max(seq), 0) + 1, %(step)s, %(kind)s, %(payload)s "
                "FROM run_event WHERE run_id = %(run_id)s RETURNING *")
EVENTS_AFTER = ("SELECT *, count(*) OVER () AS matching FROM run_event WHERE run_id = %s AND seq > %s "
                "ORDER BY seq LIMIT %s")


def _usage(stored: list[dict]) -> tuple[ModelUsage, ...]:
    return tuple(ModelUsage(**each) for each in stored)


def _run(row: dict) -> Run:
    row.pop("matching", None)
    return Run(**{**row, "usage": _usage(row["usage"])})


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

    def create(self, kind: str, company: str, request: Mapping[str, object], budget_usd: float) -> Run:
        with self._cursor() as cursor:
            return _run(cursor.execute(INSERT_RUN, (kind, company, Jsonb(dict(request)), budget_usd)).fetchone())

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
        self._execute(FINISH_RUN, (status, error, result, conversation, run_id))

    def set_usage(self, run_id: int, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        self._execute(SET_USAGE, (Jsonb([asdict(each) for each in usage]), estimated_usd, run_id))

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

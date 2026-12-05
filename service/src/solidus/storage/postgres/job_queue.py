from collections.abc import Collection, Iterator, Mapping
from contextlib import contextmanager

from psycopg import Cursor
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from solidus.kernel.facade import Job, JobKind, JobStatus
from solidus.storage.postgres.connection import ConnectionSource

INSERT_JOB = "INSERT INTO job (kind, company, payload) VALUES (%s, %s, %s) RETURNING *"
LOCK_KIND_AND_COMPANY = "SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))"
WAITING_OF_KIND = ("SELECT * FROM job WHERE kind = %s AND company = %s AND status IN ('queued', 'running') "
                   "ORDER BY id LIMIT 1")
JOB_BY_ID = "SELECT * FROM job WHERE id = %s"
WAITING_FOR_COMPANY = "SELECT * FROM job WHERE company = %s AND status IN ('queued', 'running') ORDER BY id"
CLAIM_OLDEST = ("UPDATE job SET status = 'running', started_at = now() WHERE id = ("
                "SELECT id FROM job WHERE status = 'queued' AND kind = ANY(%s) ORDER BY id LIMIT 1 "
                "FOR UPDATE SKIP LOCKED) RETURNING *")
NOTE_PROGRESS = "UPDATE job SET progress = %s WHERE id = %s AND status = 'running'"
FINISH = "UPDATE job SET status = %s, error = %s, finished_at = now() WHERE id = %s AND status = 'running'"
FAIL_RUNNING = "UPDATE job SET status = 'failed', error = %s, finished_at = now() WHERE status = 'running' RETURNING *"


def _job(row: dict | None) -> Job | None:
    return None if row is None else Job(**row)


class PostgresJobQueue:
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

    @contextmanager
    def _transaction(self) -> Iterator[Cursor[dict]]:
        connection = self._connections.checkout()
        try:
            with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
                yield cursor
        finally:
            self._connections.give_back(connection)

    def enqueue(self, kind: JobKind, company: str, payload: Mapping[str, object]) -> Job:
        with self._cursor() as cursor:
            return _job(cursor.execute(INSERT_JOB, (kind, company, Jsonb(dict(payload)))).fetchone())

    def enqueue_unless_waiting(self, kind: JobKind, company: str, payload: Mapping[str, object]) -> Job:
        with self._transaction() as cursor:
            cursor.execute(LOCK_KIND_AND_COMPANY, (kind, company))
            waiting = cursor.execute(WAITING_OF_KIND, (kind, company)).fetchone()
            if waiting is not None:
                return _job(waiting)
            return _job(cursor.execute(INSERT_JOB, (kind, company, Jsonb(dict(payload)))).fetchone())

    def get(self, job_id: int) -> Job | None:
        with self._cursor() as cursor:
            return _job(cursor.execute(JOB_BY_ID, (job_id,)).fetchone())

    def waiting(self, company: str) -> list[Job]:
        with self._cursor() as cursor:
            return [_job(row) for row in cursor.execute(WAITING_FOR_COMPANY, (company,)).fetchall()]

    def claim(self, kinds: Collection[JobKind]) -> Job | None:
        if not kinds:
            return None
        with self._cursor() as cursor:
            return _job(cursor.execute(CLAIM_OLDEST, (list(kinds),)).fetchone())

    def note(self, job_id: int, progress: str) -> None:
        with self._cursor() as cursor:
            cursor.execute(NOTE_PROGRESS, (progress, job_id))

    def finish(self, job_id: int, status: JobStatus, error: str | None = None) -> None:
        with self._cursor() as cursor:
            cursor.execute(FINISH, (status, error, job_id))

    def fail_running(self, error: str) -> list[Job]:
        with self._cursor() as cursor:
            failed = cursor.execute(FAIL_RUNNING, (error,)).fetchall()
        return sorted((_job(row) for row in failed), key=lambda job: job.id)

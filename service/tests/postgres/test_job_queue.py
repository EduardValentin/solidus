import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from port_contracts.job_queue import *  # noqa: F401,F403
from postgres.conftest import OneConnection
from solidus.storage.postgres.connection import connect, PooledConnections
from solidus.storage.postgres.job_queue import PostgresJobQueue

pytestmark = pytest.mark.postgres

THREADS = 8
INVENTED_COMPANY = "QUEUETEST"


@pytest.fixture
def queue(connection):
    return PostgresJobQueue(OneConnection(connection))


@pytest.fixture
def pooled_queue(database_url):
    connections = PooledConnections(database_url, max_size=THREADS)
    try:
        yield PostgresJobQueue(connections)
    finally:
        connections.close()
        with connect(database_url) as cleanup:
            cleanup.execute("DELETE FROM job WHERE company = %s", (INVENTED_COMPANY,))


def _claim_until_none(queue) -> list[int]:
    claimed = []
    while (job := queue.claim(["load_company"])) is not None:
        claimed.append(job.id)
    return claimed


def test_jobs_claimed_by_many_threads_are_each_claimed_once(pooled_queue):
    queued = sorted(pooled_queue.enqueue("load_company", INVENTED_COMPANY, {}).id for _ in range(20))

    with ThreadPoolExecutor(THREADS) as pool:
        claims = list(pool.map(lambda _: _claim_until_none(pooled_queue), range(THREADS)))

    assert sorted(job_id for claimed in claims for job_id in claimed) == queued


def test_many_threads_asking_at_once_end_with_one_waiting_job(pooled_queue):
    released_together = threading.Barrier(THREADS)

    def ask(_):
        released_together.wait()
        return pooled_queue.enqueue_unless_waiting("refresh_company", INVENTED_COMPANY, {}).id

    with ThreadPoolExecutor(THREADS) as pool:
        answered = set(pool.map(ask, range(THREADS)))

    assert len(answered) == 1
    assert [job.id for job in pooled_queue.waiting(INVENTED_COMPANY)] == list(answered)

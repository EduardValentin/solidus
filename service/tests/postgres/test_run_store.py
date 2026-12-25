from concurrent.futures import ThreadPoolExecutor

import pytest

from port_contracts.run_store import *  # noqa: F401,F403
from port_contracts.run_store import ALFA, COMPANIES, create
from postgres.conftest import OneConnection
from solidus.storage.postgres.connection import connect, PooledConnections
from solidus.storage.postgres.job_queue import PostgresJobQueue
from solidus.storage.postgres.run_store import PostgresRunStore

pytestmark = pytest.mark.postgres

THREADS = 8
INVENTED_COMPANY = "RUNTEST"
INSERT_COMPANY = "INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES (%s, '1', %s, '--05-31')"


@pytest.fixture
def run_store(connection):
    for ticker in COMPANIES:
        connection.execute(INSERT_COMPANY, (ticker, ticker))
    return PostgresRunStore(OneConnection(connection))


@pytest.fixture
def queue_job(connection):
    queue = PostgresJobQueue(OneConnection(connection))
    return lambda company: queue.enqueue("agent_run", company, {}).id


@pytest.fixture
def pooled_run_store(database_url):
    with connect(database_url) as setup:
        setup.execute(INSERT_COMPANY, (INVENTED_COMPANY, INVENTED_COMPANY))
    connections = PooledConnections(database_url, max_size=THREADS)
    try:
        yield PostgresRunStore(connections)
    finally:
        connections.close()
        with connect(database_url) as cleanup:
            cleanup.execute("DELETE FROM run WHERE company = %s", (INVENTED_COMPANY,))
            cleanup.execute("DELETE FROM company WHERE ticker = %s", (INVENTED_COMPANY,))


def test_events_added_by_many_threads_get_distinct_numbers(pooled_run_store):
    run = create(pooled_run_store, INVENTED_COMPANY)

    with ThreadPoolExecutor(THREADS) as pool:
        added = list(pool.map(lambda _: pooled_run_store.add_event(run.id, None, "text", {}), range(40)))

    assert sorted(event.seq for event in added) == list(range(1, 41))

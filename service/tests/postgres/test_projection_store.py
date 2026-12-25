import threading
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import closing

import pytest

from port_contracts.projection_store import *  # noqa: F401,F403
from port_contracts.projection_store import ALFA, BRAV, LATER, projection, save
from postgres.conftest import OneConnection
from solidus.collection.ports.facade import DatabaseBusy
from solidus.storage.postgres import projection_store
from solidus.storage.postgres.connection import connect, PooledConnections
from solidus.storage.postgres.projection_store import PostgresProjectionStore

pytestmark = pytest.mark.postgres

ADD_COMPANY = "INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES (%s, %s, %s, '1231')"


def add_companies(connection):
    for number, ticker in enumerate((ALFA, BRAV)):
        connection.execute(ADD_COMPANY, (ticker, str(number), ticker))


@pytest.fixture
def store(connection):
    add_companies(connection)
    return PostgresProjectionStore(OneConnection(connection))


@pytest.fixture
def committing_store(database_url):
    with connect(database_url) as setup:
        add_companies(setup)
    connections = PooledConnections(database_url)
    try:
        yield PostgresProjectionStore(connections)
    finally:
        connections.close()
        with connect(database_url) as cleanup:
            cleanup.execute("DELETE FROM projection_tree WHERE company = ANY(%s)", ([ALFA, BRAV],))
            cleanup.execute("DELETE FROM company WHERE ticker = ANY(%s)", ([ALFA, BRAV],))


def test_a_second_writer_waits_for_the_company_lock(committing_store):
    holding, release = threading.Event(), threading.Event()

    def hold_the_company():
        with committing_store.writing(ALFA) as writer:
            holding.set()
            release.wait(timeout=5)
            writer.replace(projection())

    def write_after():
        with committing_store.writing(ALFA) as writer:
            found = writer.stored()
            writer.replace(projection(changed_at=LATER))
        return found

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(hold_the_company)
            assert holding.wait(timeout=5)
            second = pool.submit(write_after)
            finished, _ = wait([second], timeout=0.5)
            assert not finished
            release.set()
            first.result(timeout=5)
            assert second.result(timeout=5) == projection()
    finally:
        release.set()


def test_a_company_the_company_store_holds_is_reported_as_busy(committing_store, committing_storage, monkeypatch):
    monkeypatch.setattr("solidus.storage.postgres.company_lock.COMPANY_LOCK_TIMEOUT_SECONDS", 0.2)
    with closing(committing_storage.open()) as holder, holder.transaction():
        holder.lock_company(ALFA)
        with pytest.raises(DatabaseBusy):
            with committing_store.writing(ALFA):
                pass


def test_a_read_never_mixes_two_saves(committing_store, monkeypatch):
    save(committing_store, projection())
    read_rows = projection_store._rows
    saves_left = [projection(revenue=2000.0, changed_at=LATER)]

    def save_between_tables(cursor, query, company):
        rows = read_rows(cursor, query, company)
        if saves_left:
            save(committing_store, saves_left.pop())
        return rows

    monkeypatch.setattr(projection_store, "_rows", save_between_tables)

    assert committing_store.stored(ALFA) == projection()
    assert committing_store.stored(ALFA) == projection(revenue=2000.0, changed_at=LATER)

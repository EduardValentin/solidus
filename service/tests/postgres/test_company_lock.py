import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import closing

import psycopg
import pytest

from research_data.domain.records import LineItemMapping
from research_data.store.postgres.connection import connect
from research_data.usecases.errors import DatabaseBusy

pytestmark = pytest.mark.postgres
TICKER = "LOCKTEST"


def mapping(expression):
    return LineItemMapping("revenue", expression, None, None, "agent")


def add_a_mapping(storage, expression, while_locked=lambda: None):
    with closing(storage.open()) as store, store.transaction():
        store.lock_company(TICKER)
        saved = store.mappings(TICKER)
        while_locked()
        store.replace_mappings(TICKER, "revenue", [*saved, mapping(expression)])


def remove_the_mappings(storage):
    with closing(storage.open()) as store:
        store.replace_mappings(TICKER, "revenue", [])


def end_the_connection_that_holds_a_company_lock(database_url):
    with connect(database_url) as other:
        other.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_locks WHERE locktype = 'advisory' AND classid = 1 "
            "AND objsubid = 2 AND granted AND pid <> pg_backend_pid() "
            "AND database = (SELECT oid FROM pg_database WHERE datname = current_database())")


def test_a_second_writer_waits_for_the_first_and_both_writes_remain(committing_storage):
    holding, release = threading.Event(), threading.Event()

    def hold_until_released():
        holding.set()
        release.wait(timeout=5)

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(add_a_mapping, committing_storage, "first", hold_until_released)
            assert holding.wait(timeout=5)
            second = pool.submit(add_a_mapping, committing_storage, "second")
            finished, _ = wait([second], timeout=0.5)
            assert not finished
            release.set()
            first.result(timeout=5)
            second.result(timeout=5)
        with closing(committing_storage.open_read_only()) as reader:
            assert [each.expression for each in reader.mappings(TICKER)] == ["first", "second"]
    finally:
        release.set()
        remove_the_mappings(committing_storage)


def test_a_company_locked_for_longer_than_the_wait_is_reported_as_busy(committing_storage, monkeypatch):
    monkeypatch.setattr("research_data.store.postgres.company_store.COMPANY_LOCK_TIMEOUT_SECONDS", 0.2)
    with closing(committing_storage.open()) as holder, holder.transaction():
        holder.lock_company(TICKER)
        with closing(committing_storage.open()) as waiter:
            with pytest.raises(DatabaseBusy):
                with waiter.transaction():
                    waiter.lock_company(TICKER)


def test_another_company_is_not_kept_waiting(committing_storage):
    with closing(committing_storage.open()) as holder, holder.transaction():
        holder.lock_company(TICKER)
        with closing(committing_storage.open()) as other, other.transaction():
            other.lock_company("OTHERTEST")


def test_a_writer_whose_connection_ends_leaves_nothing_and_frees_the_company(committing_storage, database_url):
    try:
        with closing(committing_storage.open()) as writer:
            with pytest.raises(psycopg.OperationalError):
                with writer.transaction():
                    writer.lock_company(TICKER)
                    writer.replace_mappings(TICKER, "revenue", [mapping("lost")])
                    end_the_connection_that_holds_a_company_lock(database_url)
                    writer.mappings(TICKER)
        started = time.monotonic()
        add_a_mapping(committing_storage, "kept")
        assert time.monotonic() - started < 5
        with closing(committing_storage.open_read_only()) as reader:
            assert [each.expression for each in reader.mappings(TICKER)] == ["kept"]
    finally:
        remove_the_mappings(committing_storage)

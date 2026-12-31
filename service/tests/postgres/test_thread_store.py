import pytest

from port_contracts.thread_store import *  # noqa: F401,F403
from port_contracts.thread_store import COMPANIES
from postgres.conftest import OneConnection
from solidus.storage.postgres.run_store import PostgresRunStore
from solidus.storage.postgres.thread_store import PostgresThreadStore

pytestmark = pytest.mark.postgres

INSERT_COMPANY = "INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES (%s, '1', %s, '--05-31')"


@pytest.fixture
def thread_store(connection):
    for ticker in COMPANIES:
        connection.execute(INSERT_COMPANY, (ticker, ticker))
    return PostgresThreadStore(OneConnection(connection))


@pytest.fixture
def run_id(connection):
    runs = PostgresRunStore(OneConnection(connection))
    return lambda company: runs.create("single_agent", company, {}, 1.0).id


def test_reading_edits_are_ordered_and_reject_stale_or_skipped_revisions(thread_store):
    first, second = COMPANIES[:2]
    assert thread_store.append_edit(first, 0, {"action": "Pin"})
    assert not thread_store.append_edit(first, 0, {"action": "Stale"})
    assert not thread_store.append_edit(first, 2, {"action": "Skipped"})
    assert thread_store.append_edit(first, 1, {"action": "Undo"})
    assert thread_store.edits(first) == [{"action": "Pin"}, {"action": "Undo"}]
    assert thread_store.edits(second) == []

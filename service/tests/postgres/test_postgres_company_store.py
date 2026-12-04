import pytest

from contracts.company_store import *  # noqa: F401,F403
from contracts.company_store import COLLECTED_AT, LATER, company
from research_data.store.postgres.company_store import RELATIONS
from research_data.store.postgres.connection import PooledConnections
from research_data.usecases.ports.company_store import READABLE_TABLES

pytestmark = pytest.mark.postgres


def test_every_readable_table_has_a_relation():
    assert set(RELATIONS) == set(READABLE_TABLES)


def test_collecting_again_keeps_the_favourite_mark(store, connection):
    store.upsert_company(company("NKE"), COLLECTED_AT)
    connection.execute("UPDATE company SET favourite = TRUE WHERE ticker = 'NKE'")
    store.upsert_company(company("NKE"), LATER)
    assert connection.execute("SELECT favourite, collected_at FROM company").fetchall() == [(True, LATER)]


def test_a_pooled_connection_commits_each_statement_and_speaks_utc(database_url):
    connections = PooledConnections(database_url)
    try:
        opened = connections.checkout()
        assert opened.autocommit is True
        assert opened.execute("SHOW timezone").fetchone() == ("UTC",)
        connections.give_back(opened)
    finally:
        connections.close()

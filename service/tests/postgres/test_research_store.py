from contextlib import closing

import pytest

from port_contracts.research_store import *  # noqa: F401,F403
from port_contracts.research_store import ALFA, COMPANIES, JUDGMENT, LATER, SECTION, STAMP
from postgres.conftest import OneConnection
from solidus.collection.ports.facade import DatabaseBusy
from solidus.storage.postgres.connection import PooledConnections
from solidus.storage.postgres.research_store import PostgresResearchStore

pytestmark = pytest.mark.postgres


@pytest.fixture
def research_store(connection):
    for ticker in COMPANIES:
        connection.execute("INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES (%s, '1', %s, '--05-31')",
                           (ticker, ticker))
    connection.execute("INSERT INTO run (id, kind, company, budget_usd) OVERRIDING SYSTEM VALUE "
                       "VALUES (%s, 'single_agent', %s, 1)", (SECTION.run_id, ALFA))
    return PostgresResearchStore(OneConnection(connection))


@pytest.mark.parametrize("write", [
    lambda store: store.save_section(SECTION),
    lambda store: store.confirm_judgment(ALFA, JUDGMENT.target, STAMP, LATER),
], ids=["save_section", "confirm_judgment"])
def test_a_write_while_the_company_is_held_is_refused_as_busy(committing_storage, database_url, monkeypatch, write):
    monkeypatch.setattr("solidus.storage.postgres.company_lock.COMPANY_LOCK_TIMEOUT_SECONDS", 0.2)
    connections = PooledConnections(database_url)
    try:
        with closing(committing_storage.open()) as holder, holder.transaction():
            holder.lock_company(ALFA)
            with pytest.raises(DatabaseBusy):
                write(PostgresResearchStore(connections))
    finally:
        connections.close()

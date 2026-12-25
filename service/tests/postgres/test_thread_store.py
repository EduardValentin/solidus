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

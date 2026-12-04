import psycopg
import pytest

from postgres_database import database_url_for_tests, fresh_database
from research_data.store.postgres.company_store import PostgresStorage
from research_data.store.postgres.connection import PooledConnections, connect


@pytest.fixture(scope="session")
def database_url() -> str:
    try:
        return fresh_database()
    except psycopg.OperationalError as error:
        pytest.fail(f"no Postgres answers at {database_url_for_tests()} ({error}); "
                    "start one with: docker compose up -d postgres")


@pytest.fixture
def connection(database_url):
    with connect(database_url) as opened:
        with opened.transaction(force_rollback=True):
            yield opened


class OneConnection:
    def __init__(self, connection) -> None:
        self._connection = connection

    def checkout(self):
        return self._connection

    def give_back(self, connection) -> None:
        pass


@pytest.fixture
def storage(connection) -> PostgresStorage:
    return PostgresStorage(OneConnection(connection))


@pytest.fixture
def store(storage):
    opened = storage.open()
    yield opened
    opened.close()


@pytest.fixture
def committing_storage(database_url):
    connections = PooledConnections(database_url)
    yield PostgresStorage(connections)
    connections.close()

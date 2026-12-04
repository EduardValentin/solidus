import psycopg
import pytest

from postgres_database import database_url_for_tests, fresh_database
from research_data.store.postgres.connection import connect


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

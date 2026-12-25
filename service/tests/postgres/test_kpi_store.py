import pytest

from port_contracts.kpi_store import *  # noqa: F401,F403
from postgres.conftest import OneConnection
from solidus.storage.postgres.kpi_store import PostgresKpiStore

pytestmark = pytest.mark.postgres

LONG_AGO = "2000-01-01T00:00:00+00:00"


@pytest.fixture
def kpi_store(connection):
    for ticker in (ALFA, BRAV):  # noqa: F405
        connection.execute("INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES (%s, %s, %s, '--12-31')",
                           (ticker, ticker, ticker))
    return PostgresKpiStore(OneConnection(connection))


def age(connection, table, column):
    connection.execute(f"UPDATE {table} SET {column} = %s", (LONG_AGO,))


def is_aged(connection, table, column):
    return connection.execute(f"SELECT {column} = %s FROM {table}", (LONG_AGO,)).fetchone()[0]


def test_defining_again_keeps_when_the_kpi_was_created(kpi_store, connection):
    kpi_store.save_definition(definition())  # noqa: F405
    age(connection, "kpi", "created_at")

    kpi_store.save_definition(definition(label="Stores in operation"))  # noqa: F405

    assert is_aged(connection, "kpi", "created_at")


@pytest.mark.parametrize("quarter", [1, None])
def test_recording_the_same_value_again_changes_nothing(kpi_store, connection, quarter):
    kpi_store.save_definition(definition())  # noqa: F405
    kpi_store.save_value(value(fiscal_quarter=quarter))  # noqa: F405
    age(connection, "kpi_value", "recorded_at")

    kpi_store.save_value(value(fiscal_quarter=quarter))  # noqa: F405
    assert is_aged(connection, "kpi_value", "recorded_at")

    kpi_store.save_value(value(fiscal_quarter=quarter, amount=13.0))  # noqa: F405
    assert not is_aged(connection, "kpi_value", "recorded_at")

import sqlite3

import pytest

from research_data.store.sqlite_store import SCHEMA_VERSION
from research_data.usecases.errors import SchemaMismatch
from research_data.usecases.collect_company import collect_company
from research_data.usecases.documents import collect_documents
from research_data.usecases.mappings import propose_mapping
from research_data.usecases.prices import collect_price
from research_data.usecases.read import read_data, read_statement_as_filed

MISMATCH = (f"this database was written with schema version {SCHEMA_VERSION + 1}; "
            f"this service uses version {SCHEMA_VERSION}; rebuild the image with docker compose build")


@pytest.fixture
def newer_database(sqlite_collected_mini):
    with sqlite3.connect(sqlite_collected_mini.database_path("MINI")) as connection:
        connection.execute("UPDATE schema_version SET version = ?", (SCHEMA_VERSION + 1,))
    connection.close()
    return sqlite_collected_mini


def test_collecting_into_a_database_of_another_version_fails_with_the_reason(newer_database):
    receipt = collect_company(newer_database, subject="MINI", ticker="MINI")
    assert (receipt.status, receipt.reason) == ("failed", MISMATCH)
    assert collect_documents(newer_database, subject="MINI", ticker="MINI").reason == MISMATCH
    assert collect_price(newer_database, subject="MINI", ticker="MINI") == {"status": "failed", "reason": MISMATCH}


def test_proposing_against_a_database_of_another_version_is_refused_with_the_reason(newer_database):
    result = propose_mapping(newer_database, subject="MINI", ticker="MINI", line_item="short_term_investments",
                             expression="mini:TreasuryBillsCurrent")
    assert not result.accepted and result.reasons == [MISMATCH]


def test_reading_a_database_of_another_version_raises(newer_database):
    with pytest.raises(SchemaMismatch):
        read_data(newer_database, subject="MINI", table="income_statement")
    with pytest.raises(SchemaMismatch):
        read_statement_as_filed(newer_database, subject="MINI", ticker="MINI", statement="income", fiscal_year=2025)

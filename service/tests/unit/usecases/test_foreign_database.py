import sqlite3

import pytest

from research_data.usecases.errors import NotAResearchDatabase
from research_data.usecases.collect_company import collect_company
from research_data.usecases.context import ServiceContext
from research_data.usecases.declarations import declare_not_reported
from research_data.usecases.documents import collect_documents
from research_data.usecases.mappings import propose_mapping
from research_data.usecases.prices import collect_price
from research_data.usecases.read import read_data, read_statement_as_filed

REFUSAL = "this file is not a readable research database: tickers/MINI/MINI.sqlite"


def a_merge_conflict(path):
    path.write_text("<<<<<<< HEAD\nversion https://git-lfs.github.com/spec/v1\n")


def a_database_of_another_application(path):
    sqlite3.connect(path).execute("CREATE TABLE other (x)").connection.close()


@pytest.fixture(params=[a_merge_conflict, a_database_of_another_application])
def foreign_file(request, sqlite_context_mini) -> ServiceContext:
    path = sqlite_context_mini.database_path("MINI")
    path.parent.mkdir(parents=True)
    request.param(path)
    return sqlite_context_mini


def test_collecting_into_a_file_that_is_not_a_research_database_fails_with_a_plain_reason(foreign_file):
    path = foreign_file.database_path("MINI")
    before = path.read_bytes()
    receipt = collect_company(foreign_file, subject="MINI", ticker="MINI")
    assert (receipt.status, receipt.reason) == ("failed", REFUSAL)
    documents = collect_documents(foreign_file, subject="MINI", ticker="MINI")
    assert (documents.status, documents.reason) == ("failed", REFUSAL)
    assert collect_price(foreign_file, subject="MINI", ticker="MINI") == {"status": "failed", "reason": REFUSAL}
    assert path.read_bytes() == before
    assert [file.name for file in path.parent.iterdir()] == ["MINI.sqlite"]


def test_a_proposal_and_a_declaration_against_such_a_file_are_refused_with_the_reason(foreign_file):
    proposal = propose_mapping(foreign_file, subject="MINI", ticker="MINI", line_item="short_term_investments",
                               expression="mini:TreasuryBillsCurrent")
    assert not proposal.accepted and proposal.reasons == [REFUSAL]
    declaration = declare_not_reported(foreign_file, subject="MINI", ticker="MINI", line_item="research_development")
    assert not declaration.accepted and declaration.reasons == [REFUSAL]


def test_reading_such_a_file_raises_the_refusal(foreign_file):
    with pytest.raises(NotAResearchDatabase, match=f"^{REFUSAL}$"):
        read_data(foreign_file, subject="MINI", table="income_statement")
    with pytest.raises(NotAResearchDatabase, match=f"^{REFUSAL}$"):
        read_statement_as_filed(foreign_file, subject="MINI", ticker="MINI", statement="income", fiscal_year=2025)

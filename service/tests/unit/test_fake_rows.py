import pytest

from research_data.usecases.ports.company_store import READABLE_TABLES
from research_data.usecases.read import read_data

COLLECTED = ("companies", "income_statement", "balance_sheet", "cash_flow", "quarters", "metrics", "segments",
             "filed_statement", "checks", "filings", "facts")


@pytest.mark.parametrize("table", COLLECTED)
def test_the_fake_returns_the_pinned_columns_of_a_collected_company(collected_mini, table):
    rows = collected_mini.store("MINI").rows(table, "MINI")
    assert rows and all(list(row) == list(READABLE_TABLES[table].columns) for row in rows)


def test_the_in_memory_context_reads_data(collected_mini):
    [revenue] = read_data(collected_mini, subject="MINI", table="income_statement", ticker="MINI",
                          filters={"line_item": "revenue", "fiscal_year": "2025"})
    assert revenue["value"] == 1000.0 and revenue["period_end"] == "2025-12-31"

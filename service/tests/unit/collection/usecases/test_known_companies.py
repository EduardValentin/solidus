from contextlib import closing
from dataclasses import replace

import pytest

from fakes.company_store import InMemoryStorage
from solidus.kernel.records import Company
from solidus.collection.usecases.projections import compute_projections
from solidus.collection.usecases.report_tables import read_table
from solidus.collection.usecases.text_figures import record_text_figure
from solidus.collection.usecases.web_documents import save_web_document

MINI = Company("MINI", "0000000002", "Mini Corp", "--12-31")
ASSUMPTIONS = {
    "revenue_growth_pct_year1": 10.0, "revenue_growth_pct_year5": 6.0,
    "net_margin_pct_year1": 12.0, "net_margin_pct_year5": 14.0,
    "fcf_margin_pct_year1": 10.0, "fcf_margin_pct_year5": 12.0,
    "share_count_change_pct": -1.0, "dividend_per_share_year1": 0.5, "dividend_growth_pct": 5.0,
    "pe_year5": 20.0,
}

OPERATIONS = {
    "read_table": lambda context: read_table(context, company="MINI", table="income_statement"),
    "record_text_figure": lambda context: record_text_figure(
        context, ticker="MINI", name="revenue_guidance", period="FY2027", number_as_written="12.5",
        scale="billions", unit="USD", document="MINI/press-release.md", passage="revenue of $12.5 billion"),
    "save_web_document": lambda context: save_web_document(
        context, ticker="MINI", url="https://investor.mini.example.com/call", name="call.md"),
    "compute_projections": lambda context: compute_projections(
        context, company="MINI", case="base", stage="proposed", assumptions=ASSUMPTIONS),
}


def outcome(operation, context):
    try:
        return "answered", operation(context)
    except Exception as error:
        return type(error), str(error)


@pytest.fixture
def empty_context(context_mini):
    storage = InMemoryStorage()
    return replace(context_mini, storage=storage, raw_tables=storage)


@pytest.fixture
def context_knowing_mini(context_mini):
    with closing(context_mini.store()) as store:
        store.register_company(MINI)
    return context_mini


@pytest.mark.parametrize("name", OPERATIONS)
def test_a_known_company_not_yet_collected_reads_as_never_collected(name, context_knowing_mini, empty_context):
    operation = OPERATIONS[name]

    assert outcome(operation, context_knowing_mini) == outcome(operation, empty_context)

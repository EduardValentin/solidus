import json

import pytest

from fakes import edit_recent_filings
from research_data.domain.records import LineItemMapping
from research_data.usecases.collect_company import collect_company
from research_data.usecases.context import ServiceContext

PROXY_ACCESSION = "0000000000-26-000012"
BROKEN_FORM4_ACCESSION = "0000000000-26-000014"


@pytest.fixture
def context_with_filings(context_mini) -> ServiceContext:
    return context_mini


@pytest.fixture
def context_without_proxy(context_mini, mini_sec) -> ServiceContext:
    edit_recent_filings(mini_sec, drop=(PROXY_ACCESSION,))
    return context_mini


@pytest.fixture
def context_with_broken_form4(context_mini, mini_sec) -> ServiceContext:
    edit_recent_filings(mini_sec, add=({
        "accessionNumber": BROKEN_FORM4_ACCESSION, "filingDate": "2026-03-03", "reportDate": "2026-03-01",
        "form": "4", "primaryDocument": "xslF345X05/form4.xml", "items": "",
    },))
    return context_mini


@pytest.fixture
def collected_mini_with_nonoperating(collected_mini) -> ServiceContext:
    collected_mini.store("MINI").add_mapping("MINI", LineItemMapping(
        "nonoperating_income", "us-gaap:InterestIncomeExpenseNonoperatingNet", None, None, "agent"))
    collect_company(collected_mini, subject="MINI", ticker="MINI")
    return collected_mini


@pytest.fixture
def collected_mini_without_own_tag_facts(context_mini, mini_sec) -> ServiceContext:
    path = mini_sec / "company_facts.json"
    payload = json.loads(path.read_text())
    del payload["facts"]["mini"]
    path.write_text(json.dumps(payload))
    collect_company(context_mini, subject="MINI", ticker="MINI")
    return context_mini


@pytest.fixture
def mini_report(collected_mini):
    def write(markers: tuple[str, ...] = ("income_statement", "balance_sheet"),
              name: str = "financials.md", before: str = "# Financials\n") -> str:
        body = "".join(f"\n<!-- table: {spec} -->\n\n<!-- end table -->\n" for spec in markers)
        path = collected_mini.workspace / "tickers" / "MINI" / name
        path.write_text(f"{before}{body}\nClosing words.\n")
        return f"tickers/MINI/{name}"

    return write

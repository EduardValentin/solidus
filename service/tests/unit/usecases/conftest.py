import json

import pytest

from fakes import edit_recent_filings
from research_data.domain.records import LineItemMapping
from research_data.usecases.collect_company import collect_company
from research_data.usecases.context import ServiceContext
from research_data.usecases.derivation import save_mapping

PROXY_ACCESSION = "0000000000-26-000012"
BROKEN_FORM4_ACCESSION = "0000000000-26-000014"


def _without_proxy(context, mini_sec):
    edit_recent_filings(mini_sec, drop=(PROXY_ACCESSION,))
    return context


def _with_broken_form4(context, mini_sec):
    edit_recent_filings(mini_sec, add=({
        "accessionNumber": BROKEN_FORM4_ACCESSION, "filingDate": "2026-03-03", "reportDate": "2026-03-01",
        "form": "4", "primaryDocument": "xslF345X05/form4.xml", "items": "",
    },))
    return context


def _collected_with_nonoperating(collected):
    save_mapping(collected.store("MINI"), "MINI", LineItemMapping(
        "nonoperating_income", "us-gaap:InterestIncomeExpenseNonoperatingNet", None, None, "agent"))
    collect_company(collected, subject="MINI", ticker="MINI")
    return collected


def _collected_without_own_tag_facts(context, mini_sec):
    path = mini_sec / "company_facts.json"
    payload = json.loads(path.read_text())
    del payload["facts"]["mini"]
    path.write_text(json.dumps(payload))
    collect_company(context, subject="MINI", ticker="MINI")
    return context


def _report_writer(collected):
    def write(markers: tuple[str, ...] = ("income_statement", "balance_sheet"),
              name: str = "financials.md", before: str = "# Financials\n") -> str:
        body = "".join(f"\n<!-- table: {spec} -->\n\n<!-- end table -->\n" for spec in markers)
        path = f"tickers/MINI/{name}"
        collected.files.save(path, f"{before}{body}\nClosing words.\n")
        return path

    return write


@pytest.fixture
def context_with_filings(context_mini) -> ServiceContext:
    return context_mini


@pytest.fixture
def context_without_proxy(context_mini, mini_sec) -> ServiceContext:
    return _without_proxy(context_mini, mini_sec)


@pytest.fixture
def context_with_broken_form4(context_mini, mini_sec) -> ServiceContext:
    return _with_broken_form4(context_mini, mini_sec)


@pytest.fixture
def collected_mini_with_nonoperating(collected_mini) -> ServiceContext:
    return _collected_with_nonoperating(collected_mini)


@pytest.fixture
def collected_mini_without_own_tag_facts(context_mini, mini_sec) -> ServiceContext:
    return _collected_without_own_tag_facts(context_mini, mini_sec)


@pytest.fixture
def mini_report(collected_mini):
    return _report_writer(collected_mini)


@pytest.fixture
def sqlite_context_with_filings(sqlite_context_mini) -> ServiceContext:
    return sqlite_context_mini


@pytest.fixture
def sqlite_context_without_proxy(sqlite_context_mini, mini_sec) -> ServiceContext:
    return _without_proxy(sqlite_context_mini, mini_sec)


@pytest.fixture
def sqlite_context_with_broken_form4(sqlite_context_mini, mini_sec) -> ServiceContext:
    return _with_broken_form4(sqlite_context_mini, mini_sec)


@pytest.fixture
def sqlite_collected_mini_with_nonoperating(sqlite_collected_mini) -> ServiceContext:
    return _collected_with_nonoperating(sqlite_collected_mini)


@pytest.fixture
def sqlite_collected_mini_without_own_tag_facts(sqlite_context_mini, mini_sec) -> ServiceContext:
    return _collected_without_own_tag_facts(sqlite_context_mini, mini_sec)


@pytest.fixture
def sqlite_mini_report(sqlite_collected_mini):
    return _report_writer(sqlite_collected_mini)

import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fakes import FakePriceSource, FakeSecSource, edit_recent_filings
from research_data.domain.records import LineItemMapping
from research_data.usecases.collect_company import collect_company
from research_data.usecases.context import ServiceContext

FIXTURES = Path(__file__).parent.parent.parent / "fixtures"
MINI_ACCESSION = "0000000000-26-000001"
COLLECTED_AT = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)


def _context(tmp_path: Path, sec_fixtures: Path, years: int) -> ServiceContext:
    return ServiceContext(tmp_path / "workspace", FakeSecSource(sec_fixtures), FakePriceSource(), years,
                          lambda: COLLECTED_AT)


@pytest.fixture
def mini_sec(tmp_path) -> Path:
    folder = tmp_path / "sec"
    shutil.copytree(FIXTURES / "sec" / "mini", folder)
    shutil.copytree(FIXTURES / "xbrl" / "mini", folder / MINI_ACCESSION, dirs_exist_ok=True)
    return folder


@pytest.fixture
def context_mini(tmp_path, mini_sec) -> ServiceContext:
    return _context(tmp_path, mini_sec, years=10)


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
def context_nike(tmp_path) -> ServiceContext:
    return _context(tmp_path, FIXTURES / "sec" / "nke-fy2026", years=1)


@pytest.fixture
def collected_mini(context_mini) -> ServiceContext:
    collect_company(context_mini, subject="MINI", ticker="MINI")
    return context_mini


@pytest.fixture
def collected_mini_with_nonoperating(collected_mini) -> ServiceContext:
    collected_mini.store("MINI").add_mapping("MINI", LineItemMapping(
        "nonoperating_income", "us-gaap:InterestIncomeExpenseNonoperatingNet", None, None, "agent"))
    collect_company(collected_mini, subject="MINI", ticker="MINI")
    return collected_mini

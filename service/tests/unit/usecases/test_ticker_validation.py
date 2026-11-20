from pathlib import Path

import pytest

from research_data.domain.tickers import InvalidTicker
from research_data.usecases.collect_company import collect_company
from research_data.usecases.documents import collect_documents
from research_data.usecases.mappings import ProposalResult, propose_mapping
from research_data.usecases.read import read_data, read_statement_as_filed

INVALID = ["../X", "/tmp/evil", "", "NK E", "ABCDEFGHIJK"]
OPERATING_INCOME_FORMULA = "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense"


def assert_nothing_created(context):
    assert not context.workspace.exists()
    assert not Path("/tmp/evil").exists() and not Path("/TMP/EVIL").exists()


@pytest.mark.parametrize("text", INVALID)
@pytest.mark.parametrize("role", ["subject", "ticker"])
def test_collect_company_refuses_an_invalid_symbol(context_mini, text, role):
    names = {"subject": "MINI", "ticker": "MINI", role: text}
    receipt = collect_company(context_mini, **names)
    assert receipt.status == "failed" and receipt.reason == f"{text} is not a valid ticker symbol"
    assert_nothing_created(context_mini)


@pytest.mark.parametrize("text", INVALID)
@pytest.mark.parametrize("role", ["subject", "ticker"])
def test_collect_documents_refuses_an_invalid_symbol(context_mini, text, role):
    names = {"subject": "MINI", "ticker": "MINI", role: text}
    receipt = collect_documents(context_mini, **names)
    assert receipt.status == "failed" and receipt.reason == f"{text} is not a valid ticker symbol"
    assert receipt.written == [] and receipt.missing == []
    assert_nothing_created(context_mini)


@pytest.mark.parametrize("text", INVALID)
@pytest.mark.parametrize("role", ["subject", "ticker"])
def test_propose_mapping_refuses_an_invalid_symbol(context_mini, text, role):
    names = {"subject": "MINI", "ticker": "MINI", role: text}
    result = propose_mapping(context_mini, line_item="operating_income", expression=OPERATING_INCOME_FORMULA, **names)
    assert result == ProposalResult(False, [f"{text} is not a valid ticker symbol"], {}, {})
    assert_nothing_created(context_mini)


@pytest.mark.parametrize("text", INVALID)
@pytest.mark.parametrize("role", ["subject", "ticker"])
def test_readers_refuse_an_invalid_symbol(context_mini, text, role):
    names = {"subject": "MINI", "ticker": "MINI", role: text}
    with pytest.raises(InvalidTicker):
        read_statement_as_filed(context_mini, statement="balance", fiscal_year=2025, **names)
    with pytest.raises(InvalidTicker):
        read_data(context_mini, table="income_statement", **names)
    assert_nothing_created(context_mini)


@pytest.mark.parametrize("text", INVALID)
def test_the_context_refuses_an_invalid_subject(context_mini, text):
    with pytest.raises(InvalidTicker):
        context_mini.database_path(text)
    with pytest.raises(InvalidTicker):
        context_mini.store(text)
    with pytest.raises(InvalidTicker):
        context_mini.documents_dir(text, "MINI")
    with pytest.raises(InvalidTicker):
        context_mini.documents_dir("MINI", text)
    assert_nothing_created(context_mini)

from pathlib import Path

import pytest

from solidus.kernel.tickers import InvalidTicker
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.context import documents_folder
from solidus.collection.usecases.documents import collect_documents
from solidus.collection.usecases.mappings import ProposalResult, propose_mapping
from solidus.collection.usecases.read import read_data, read_statement_as_filed

INVALID = ["../X", "/tmp/evil", "", "NK E", "ABCDEFGHIJK"]
OPERATING_INCOME_FORMULA = "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense"


def assert_nothing_created(context):
    assert context.files.files == {} and context.read_store().companies() == []
    assert not Path("/tmp/evil").exists() and not Path("/TMP/EVIL").exists()


@pytest.mark.parametrize("text", INVALID)
def test_collect_company_refuses_an_invalid_symbol(context_mini, text):
    receipt = collect_company(context_mini, ticker=text)
    assert receipt.status == "failed" and receipt.reason == f"{text} is not a valid ticker symbol"
    assert_nothing_created(context_mini)


@pytest.mark.parametrize("text", INVALID)
def test_collect_documents_refuses_an_invalid_symbol(context_mini, text):
    receipt = collect_documents(context_mini, ticker=text)
    assert receipt.status == "failed" and receipt.reason == f"{text} is not a valid ticker symbol"
    assert receipt.written == [] and receipt.missing == []
    assert_nothing_created(context_mini)


@pytest.mark.parametrize("text", INVALID)
def test_propose_mapping_refuses_an_invalid_symbol(context_mini, text):
    result = propose_mapping(context_mini, ticker=text, line_item="operating_income", expression=OPERATING_INCOME_FORMULA)
    assert result == ProposalResult(False, [f"{text} is not a valid ticker symbol"], {}, {})
    assert_nothing_created(context_mini)


@pytest.mark.parametrize("text", INVALID)
def test_readers_refuse_an_invalid_symbol(context_mini, text):
    with pytest.raises(InvalidTicker):
        read_statement_as_filed(context_mini, ticker=text, statement="balance", fiscal_year=2025)
    with pytest.raises(InvalidTicker):
        read_data(context_mini, table="income_statement", ticker=text)
    assert_nothing_created(context_mini)


@pytest.mark.parametrize("text", INVALID)
def test_the_documents_folder_refuses_an_invalid_symbol(context_mini, text):
    with pytest.raises(InvalidTicker):
        documents_folder(text)
    assert_nothing_created(context_mini)

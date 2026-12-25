import pytest

from solidus.collection.usecases.collect_company import collect_company
from support.ten_companies import TEN_COMPANIES


def status(receipt, item):
    return next(line.status for line in receipt.line_items if line.name == item)


@pytest.mark.live
@pytest.mark.parametrize("ticker", TEN_COMPANIES)
def test_latest_annual_report_parses_and_its_balance_sheet_foots(live_context, ticker):
    receipt = collect_company(live_context, ticker=ticker)
    assert receipt.status != "failed", receipt.reason
    assert receipt.skipped_filings == []
    assert status(receipt, "revenue") == "resolved"
    foots = [c for c in receipt.checks if c.name == "balance_sheet_foots"]
    assert foots and all(c.status == "pass" for c in foots)


@pytest.mark.live
@pytest.mark.parametrize("ticker", TEN_COMPANIES)
def test_every_breakdown_the_rule_chose_adds_up(live_context, ticker):
    receipt = collect_company(live_context, ticker=ticker)
    assert receipt.status != "failed", receipt.reason
    failed = {c.name for c in receipt.checks if c.status == "fail"}
    assert not failed & {f"breakdown:{name}" for name in receipt.chosen_breakdowns}

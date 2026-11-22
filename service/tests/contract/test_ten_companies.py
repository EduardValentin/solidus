import pytest

from research_data.usecases.collect_company import collect_company

TEN_COMPANIES = ("AAPL", "MSFT", "NKE", "NFLX", "AMZN", "AMD", "NOW", "CELH", "COST", "JNJ")


def status(receipt, item):
    return next(line.status for line in receipt.line_items if line.name == item)


@pytest.mark.live
@pytest.mark.parametrize("ticker", TEN_COMPANIES)
def test_latest_annual_report_parses_and_its_balance_sheet_foots(live_context, ticker):
    receipt = collect_company(live_context, subject=ticker, ticker=ticker)
    assert receipt.status != "failed", receipt.reason
    assert receipt.skipped_filings == []
    assert status(receipt, "revenue") == "resolved"
    foots = [c for c in receipt.checks if c.name == "balance_sheet_foots"]
    assert foots and all(c.status == "pass" for c in foots)

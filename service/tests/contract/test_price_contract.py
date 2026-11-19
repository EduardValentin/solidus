from datetime import date, timedelta

import pytest

from research_data.fetch.price_source import YahooPriceSource


@pytest.mark.live
def test_the_latest_apple_close_is_positive_and_recent():
    quote = YahooPriceSource().latest_close("AAPL")
    assert quote.close > 0
    assert date.today() - quote.as_of <= timedelta(days=10)

import pytest

from research_data.domain.tickers import InvalidTicker, ticker_symbol


@pytest.mark.parametrize("text, symbol", [("nke", "NKE"), ("BRK.B", "BRK.B"), ("bf-b", "BF-B")])
def test_a_valid_symbol_is_upper_cased(text, symbol):
    assert ticker_symbol(text) == symbol


@pytest.mark.parametrize("text", ["../X", "/tmp/evil", "", "NK E", "ABCDEFGHIJK"])
def test_anything_that_is_not_a_symbol_is_refused(text):
    with pytest.raises(InvalidTicker, match=f"^{text.replace('.', '[.]')} is not a valid ticker symbol$"):
        ticker_symbol(text)

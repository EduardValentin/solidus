import re

_SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9.\-]{0,9}")


class InvalidTicker(ValueError):
    pass


def ticker_symbol(text: str) -> str:
    symbol = text.upper()
    if _SYMBOL.fullmatch(symbol) is None:
        raise InvalidTicker(f"{text} is not a valid ticker symbol")
    return symbol

from dataclasses import dataclass
from typing import Protocol

from solidus.kernel.facade import PriceQuote, Split


class SecUnavailable(Exception):
    def __init__(self, status: int, url: str) -> None:
        super().__init__(
            f"SEC could not be reached for {url}" if status == 0 else f"SEC returned {status} for {url}"
        )
        self.status = status
        self.url = url


class SecSource(Protocol):
    def filing_url(self, cik: str, accession: str, name: str) -> str: ...
    def company_tickers(self) -> dict: ...
    def submissions(self, cik: str) -> dict: ...
    def submissions_page(self, name: str) -> dict: ...
    def company_facts(self, cik: str) -> dict: ...
    def filing_index(self, cik: str, accession: str) -> dict: ...
    def filing_file(self, cik: str, accession: str, name: str) -> bytes: ...


class PriceUnavailable(RuntimeError):
    def __init__(self, ticker: str, reason: str) -> None:
        super().__init__(f"price data for {ticker} is unavailable: {reason}")
        self.ticker = ticker
        self.reason = reason


class PriceSource(Protocol):
    def daily_closes(self, ticker: str) -> list[PriceQuote]: ...
    def splits(self, ticker: str) -> list[Split]: ...


@dataclass(frozen=True)
class WebPage:
    url: str
    content_type: str
    content: bytes


class WebUnavailable(Exception):
    pass


class WebSource(Protocol):
    def fetch(self, url: str) -> WebPage: ...

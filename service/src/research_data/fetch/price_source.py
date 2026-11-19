from typing import Protocol

from research_data.domain.records import PriceQuote, Split


class PriceSource(Protocol):
    def latest_close(self, ticker: str) -> PriceQuote: ...
    def splits(self, ticker: str) -> list[Split]: ...

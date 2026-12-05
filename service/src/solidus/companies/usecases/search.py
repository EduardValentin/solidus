from collections.abc import Sequence

from solidus.kernel.facade import ListedCompany

SEARCH_LIMIT = 20
EXACT_TICKER, TICKER_START, NAME = range(3)


def search_listed(listed: Sequence[ListedCompany], query: str) -> list[ListedCompany]:
    wanted = query.strip().casefold()
    if not wanted:
        return []
    ranked = [(rank, company.ticker, company) for company in listed
              if (rank := _match_rank(company, wanted)) is not None]
    return [company for _, _, company in sorted(ranked, key=lambda entry: entry[:2])][:SEARCH_LIMIT]


def _match_rank(company: ListedCompany, wanted: str) -> int | None:
    ticker = company.ticker.casefold()
    if ticker == wanted:
        return EXACT_TICKER
    if ticker.startswith(wanted):
        return TICKER_START
    if wanted in company.name.casefold():
        return NAME
    return None

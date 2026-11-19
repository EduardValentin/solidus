from collections.abc import Collection
from datetime import date

from research_data.domain.records import Company, Fact, Filing, Period


class UnknownTicker(LookupError):
    pass


def _cik(value: int | str) -> str:
    return str(value).zfill(10)


def find_company(tickers_payload: dict, ticker: str) -> tuple[str, str]:
    """company_tickers.json: a dict of entries.
    cik_str: the company identifier, padded to ten digits
    ticker: the exchange symbol, matched case-insensitively
    title: the company name
    """
    wanted = ticker.upper()
    for entry in tickers_payload.values():
        if entry["ticker"].upper() == wanted:
            return _cik(entry["cik_str"]), entry["title"]
    raise UnknownTicker(ticker)


def parse_company(submissions: dict, ticker: str) -> Company:
    """submissions JSON, top level.
    name: the company name
    cik: the company identifier, padded to ten digits
    fiscalYearEnd: month and day the fiscal year ends, MMDD
    """
    return Company(
        ticker=ticker.upper(),
        cik=_cik(submissions["cik"]),
        name=submissions["name"],
        fiscal_year_end=submissions["fiscalYearEnd"],
    )


def parse_filings(submissions_or_page: dict) -> list[Filing]:
    """submissions JSON under filings.recent, or a page file at its top level; parallel arrays.
    accessionNumber: the filing identifier
    form: the form type, such as 10-K or 8-K
    filingDate: the date the filing was made
    reportDate: the period the filing covers; empty when none
    primaryDocument: the file name of the main document
    items: comma-separated 8-K item numbers; empty for other forms
    """
    columns = submissions_or_page.get("filings", {}).get("recent", submissions_or_page)
    items = columns.get("items") or [""] * len(columns["accessionNumber"])
    return [
        Filing(
            accession=accession,
            form=form,
            filed=date.fromisoformat(filed),
            period_end=date.fromisoformat(report) if report else None,
            primary_document=document,
            items=item,
        )
        for accession, form, filed, report, document, item in zip(
            columns["accessionNumber"],
            columns["form"],
            columns["filingDate"],
            columns["reportDate"],
            columns["primaryDocument"],
            items,
        )
    ]


def older_pages(submissions: dict, since: date) -> list[str]:
    """submissions JSON under filings.files, a list of entries.
    name: the page file to fetch
    filingTo: the date of the newest filing on that page
    (filingFrom, the oldest filing on the page, is not read)
    """
    return [
        page["name"]
        for page in submissions["filings"]["files"]
        if date.fromisoformat(page["filingTo"]) >= since
    ]


def parse_company_facts(payload: dict, concepts: Collection[str] | None = None) -> list[Fact]:
    """companyfacts JSON, entries under facts.<taxonomy>.<Concept>.units.<unit>.
    start: first day of the period; absent for a point-in-time value
    end: last day of the period, or the point in time
    val: the reported number
    accn: the filing the value was reported in
    form: the form type of that filing
    filed: the date of that filing
    (fy, fp and frame describe the filing, not the fact, and are not read)
    """
    facts = []
    for taxonomy, taxonomy_concepts in payload["facts"].items():
        for name, concept_body in taxonomy_concepts.items():
            concept = f"{taxonomy}:{name}"
            if concepts is not None and concept not in concepts:
                continue
            for unit, entries in concept_body["units"].items():
                for entry in entries:
                    start = entry.get("start")
                    facts.append(
                        Fact(
                            concept=concept,
                            unit=unit,
                            period=Period(
                                date.fromisoformat(start) if start else None,
                                date.fromisoformat(entry["end"]),
                            ),
                            value=entry["val"],
                            accession=entry["accn"],
                            form=entry["form"],
                            filed=date.fromisoformat(entry["filed"]),
                        )
                    )
    return facts

from collections import Counter, defaultdict
from collections.abc import Collection
from datetime import date

from solidus.collection.ports.facade import UnknownTicker
from solidus.kernel.facade import Company, Fact, Filing, ListedCompany, MalformedPayload, Period

ANNUAL_REPORT_FORM = "10-K"


def _require(mapping: dict, field: str, endpoint: str):
    if not isinstance(mapping, dict) or field not in mapping:
        raise MalformedPayload(f"{endpoint} payload is missing {field}")
    return mapping[field]


def _date(text: str, endpoint: str) -> date:
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise MalformedPayload(f"{endpoint} payload has a bad date {text!r}") from None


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
        if _require(entry, "ticker", "ticker list").upper() == wanted:
            return _cik(_require(entry, "cik_str", "ticker list")), _require(entry, "title", "ticker list")
    raise UnknownTicker(ticker)


def listed_companies(tickers_payload: dict) -> list[ListedCompany]:
    """company_tickers.json: a dict of entries.
    ticker: the exchange symbol
    title: the company name
    """
    return [
        ListedCompany(_require(entry, "ticker", "ticker list"), _require(entry, "title", "ticker list"))
        for entry in tickers_payload.values()
    ]


def parse_company(submissions: dict, ticker: str) -> Company:
    """submissions JSON, top level.
    name: the company name
    cik: the company identifier, padded to ten digits
    fiscalYearEnd: month and day the fiscal year ends, MMDD
    sic: the SEC's industry code, four digits; empty for some filers
    """
    fiscal_year_end = _require(submissions, "fiscalYearEnd", "submissions")
    if not fiscal_year_end:
        raise MalformedPayload("submissions payload is missing fiscalYearEnd")
    return Company(
        ticker=ticker.upper(),
        cik=_cik(_require(submissions, "cik", "submissions")),
        name=_require(submissions, "name", "submissions"),
        fiscal_year_end=fiscal_year_end,
        sic=submissions.get("sic") or None,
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
    if "filings" in submissions_or_page:
        columns = _require(submissions_or_page["filings"], "recent", "submissions")
    else:
        columns = submissions_or_page
    accessions, forms, filed_dates, report_dates, documents, items = (
        _require(columns, field, "submissions")
        for field in (
            "accessionNumber",
            "form",
            "filingDate",
            "reportDate",
            "primaryDocument",
            "items",
        )
    )
    try:
        rows = list(zip(accessions, forms, filed_dates, report_dates, documents, items, strict=True))
    except ValueError:
        raise MalformedPayload("submissions payload has columns of different lengths") from None
    return [
        Filing(
            accession=accession,
            form=form,
            filed=_date(filed, "submissions"),
            period_end=_date(report, "submissions") if report else None,
            primary_document=document,
            items=item,
        )
        for accession, form, filed, report, document, item in rows
    ]


def older_pages(submissions: dict, since: date) -> list[str]:
    """submissions JSON under filings.files, a list of entries.
    name: the page file to fetch
    filingTo: the date of the newest filing on that page
    (filingFrom, the oldest filing on the page, is not read)
    """
    pages = _require(_require(submissions, "filings", "submissions"), "files", "submissions")
    return [
        _require(page, "name", "submissions")
        for page in pages
        if _date(_require(page, "filingTo", "submissions"), "submissions") >= since
    ]


def parse_company_facts(payload: dict, concepts: Collection[str] | None = None) -> list[Fact]:
    """companyfacts JSON, entries under facts.<taxonomy>.<Concept>.units.<unit>.
    start: first day of the period; absent for a point-in-time value
    end: last day of the period, or the point in time
    val: the reported number
    accn: the filing the value was reported in
    form: the form type of that filing
    filed: the date of that filing
    (fy, fp and frame describe the filing, not the fact; fy is read by parse_reported_fiscal_years)
    """
    facts = []
    for taxonomy, taxonomy_concepts in _require(payload, "facts", "company facts").items():
        for name, concept_body in taxonomy_concepts.items():
            concept = f"{taxonomy}:{name}"
            if concepts is not None and concept not in concepts:
                continue
            for unit, entries in _require(concept_body, "units", "company facts").items():
                for entry in entries:
                    start = entry.get("start")
                    facts.append(
                        Fact(
                            concept=concept,
                            unit=unit,
                            period=Period(
                                _date(start, "company facts") if start else None,
                                _date(_require(entry, "end", "company facts"), "company facts"),
                            ),
                            value=_require(entry, "val", "company facts"),
                            accession=_require(entry, "accn", "company facts"),
                            form=_require(entry, "form", "company facts"),
                            filed=_date(_require(entry, "filed", "company facts"), "company facts"),
                        )
                    )
    return facts


def parse_reported_fiscal_years(payload: dict) -> dict[str, int]:
    """companyfacts JSON, entries under facts.<taxonomy>.<Concept>.units.<unit>, annual reports only.
    accn: the filing the value was reported in
    form: the form type of that filing; only forms starting with 10-K are read
    fy: the fiscal year the filing states for itself; entries without one are skipped
    """
    stated: dict[str, Counter[int]] = defaultdict(Counter)
    for taxonomy_concepts in _require(payload, "facts", "company facts").values():
        for concept_body in taxonomy_concepts.values():
            for entries in _require(concept_body, "units", "company facts").values():
                for entry in entries:
                    form, fiscal_year = _require(entry, "form", "company facts"), entry.get("fy")
                    if fiscal_year is None or not form.startswith(ANNUAL_REPORT_FORM):
                        continue
                    stated[_require(entry, "accn", "company facts")][fiscal_year] += 1
    return {accession: counts.most_common(1)[0][0] for accession, counts in stated.items()}

import json
import logging
import re
from collections.abc import Sequence
from contextlib import closing
from dataclasses import asdict, dataclass, field, replace
from datetime import date

from research_data.aggregate.annual import FiscalYearReference, fiscal_year_of, fiscal_year_reference
from research_data.aggregate.risk_changes import risk_changes
from research_data.domain.errors import MalformedPayload
from research_data.domain.records import Filing, InsiderTransaction
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.fetch.sec_http import SecUnavailable
from research_data.parse.annual_report import split_annual_report
from research_data.parse.filing_index import parse_document_list
from research_data.parse.form4 import parse_form4, parse_form4_issuer
from research_data.parse.html_text import html_to_text
from research_data.parse.sec_json import (
    UnknownTicker,
    find_company,
    older_pages,
    parse_company_facts,
    parse_filings,
    parse_reported_fiscal_years,
)
from research_data.store.sqlite_store import DatabaseBusy, SchemaMismatch
from research_data.usecases.context import ServiceContext

ANNUAL_REPORT_FORM = "10-K"
ANNUAL_REPORTS_KEPT = 2
SECTIONS = ("business", "risk_factors", "management_discussion", "market_risk", "notes")
CURRENT_REPORT_FORM = "8-K"
RESULTS_ITEM = "2.02"
EXECUTIVE_CHANGE_ITEM = "5.02"
EXECUTIVE_CHANGE_YEARS = 2
PRESS_RELEASE_TYPE = "EX-99.1"
PRESS_RELEASE_YEARS = 2
PROXY_FORM = "DEF 14A"
OWNERSHIP_FORMS = frozenset({"4", "4/A"})
INSIDER_YEARS = 1
XSL_RENDERING = re.compile(r"^xsl[^/]*/")
FILE_NAME = re.compile(r"[\w.\-]+")
CALENDAR_YEAR_FOLDERS = "fiscal-year names: company facts unavailable, folders use the calendar year"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DocumentReceipt:
    status: str
    written: list[dict]
    missing: list[str]
    reason: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class _Document:
    kind: str
    accession: str
    period_end: date | None
    path: str
    content: str


@dataclass
class _Collected:
    documents: list[_Document] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    transactions: list[InsiderTransaction] = field(default_factory=list)


def collect_documents(context: ServiceContext, *, subject: str, ticker: str) -> DocumentReceipt:
    try:
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    except InvalidTicker as error:
        return _failed(str(error))
    try:
        collected = _Collector(context, subject, ticker).collect()
    except UnknownTicker:
        return _failed(f"{ticker} is not a ticker the SEC lists")
    except (SecUnavailable, MalformedPayload) as error:
        return _failed(str(error))
    except Exception as error:
        logger.exception("collecting documents for %s failed", ticker)
        return _failed(f"internal error: {type(error).__name__}: {error}")
    try:
        _store(context, subject, ticker, collected)
    except (SchemaMismatch, DatabaseBusy, OSError) as error:
        return _failed(str(error))
    return DocumentReceipt(
        status="complete_with_gaps" if collected.missing else "complete",
        written=[
            {"kind": document.kind, "path": document.path,
             "period": None if document.period_end is None else document.period_end.isoformat()}
            for document in collected.documents
        ],
        missing=collected.missing,
    )


def _failed(reason: str) -> DocumentReceipt:
    return DocumentReceipt("failed", [], [], reason)


def _store(context: ServiceContext, subject: str, ticker: str, collected: _Collected) -> None:
    with closing(context.store(subject)) as store:
        for document in collected.documents:
            path = context.workspace / document.path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(document.content, encoding="utf-8")
        with store.transaction():
            for document in collected.documents:
                store.add_document(ticker, document.kind, document.accession, document.period_end, document.path)
            store.replace_insider_transactions(ticker, collected.transactions)
        store.compact()


def _years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def _newest_first(filings: Sequence[Filing]) -> list[Filing]:
    return sorted(filings, key=lambda filing: filing.filed, reverse=True)


def _is_file_name(name: str) -> bool:
    return FILE_NAME.fullmatch(name) is not None and name.strip(".") != ""


def _dated_names(prefix: str, filings: Sequence[Filing]) -> dict[str, str]:
    names: dict[str, str] = {}
    taken: set[str] = set()
    for filing in sorted(filings, key=lambda f: f.filed):
        dated = _release_date(filing)
        names[filing.accession] = (
            f"{prefix}-{dated}-{filing.accession}.md" if dated in taken else f"{prefix}-{dated}.md")
        taken.add(dated)
    return names


def _release_date(filing: Filing) -> str:
    return (filing.period_end or filing.filed).isoformat()


def _fiscal_year_name(period_end: date, reference: FiscalYearReference | None) -> int:
    fiscal_year = None if reference is None else fiscal_year_of(period_end, reference)
    return period_end.year if fiscal_year is None else fiscal_year


def _period_end(filing: Filing) -> date:
    if filing.period_end is None:
        raise MalformedPayload(f"submissions payload has no report date for annual report {filing.accession}")
    return filing.period_end


class _Collector:
    def __init__(self, context: ServiceContext, subject: str, ticker: str) -> None:
        self._context = context
        self._sec = context.sec
        self._ticker = ticker
        self._folder = context.documents_dir(subject, ticker)
        self._cik = ""
        self._collected = _Collected()

    def collect(self) -> _Collected:
        self._cik, _ = find_company(self._sec.company_tickers(), self._ticker)
        submissions = self._sec.submissions(self._cik)
        filings = parse_filings(submissions)
        latest_filed = max((filing.filed for filing in filings), default=self._context.now().date())
        for page in older_pages(submissions, _years_before(latest_filed, PRESS_RELEASE_YEARS)):
            filings.extend(parse_filings(self._sec.submissions_page(page)))
        self._annual_reports(filings)
        self._press_releases(filings, _years_before(latest_filed, PRESS_RELEASE_YEARS))
        self._executive_changes(filings, _years_before(latest_filed, EXECUTIVE_CHANGE_YEARS))
        self._proxy_statement(filings)
        self._insider_transactions(filings, _years_before(latest_filed, INSIDER_YEARS))
        return self._collected

    def _annual_reports(self, filings: Sequence[Filing]) -> None:
        reports = _newest_first([f for f in filings if f.form == ANNUAL_REPORT_FORM])[:ANNUAL_REPORTS_KEPT]
        if not reports:
            self._collected.missing.append("annual report")
        reference = self._fiscal_year_reference() if reports else None
        risk_factors = []
        for report in reports:
            period_end = _period_end(report)
            year = _fiscal_year_name(period_end, reference)
            sections = split_annual_report(self._fetch(report, report.primary_document))
            for section in SECTIONS:
                if section not in sections:
                    self._collected.missing.append(f"{section} of the {year} annual report")
                    continue
                self._write(f"annual_report_{section}", report, period_end,
                            f"annual-report-{year}/{section}.md", sections[section] + "\n")
            risk_factors.append(sections.get("risk_factors"))
        if len(risk_factors) < ANNUAL_REPORTS_KEPT or None in risk_factors:
            self._collected.missing.append("risk-factor changes")
            return
        current, previous = risk_factors
        changes = json.dumps(risk_changes(previous, current), indent=2, ensure_ascii=False) + "\n"
        self._write("risk_factor_changes", reports[0], reports[0].period_end, "risk-factor-changes.json", changes)

    def _fiscal_year_reference(self) -> FiscalYearReference | None:
        try:
            company_facts = self._sec.company_facts(self._cik)
            return fiscal_year_reference(
                parse_company_facts(company_facts), parse_reported_fiscal_years(company_facts))
        except (SecUnavailable, MalformedPayload):
            logger.warning("company facts are unavailable for %s, so reports are named by calendar year", self._ticker)
            self._collected.missing.append(CALENDAR_YEAR_FOLDERS)
            return None

    def _press_releases(self, filings: Sequence[Filing], since: date) -> None:
        results = [
            f for f in filings
            if f.form == CURRENT_REPORT_FORM and RESULTS_ITEM in f.items.split(",") and f.filed > since
        ]
        names = _dated_names("press-release", results)
        for filing in _newest_first(results):
            documents = parse_document_list(self._fetch(filing, f"{filing.accession}-index.html"))
            exhibit = next((d for d in documents if d.type == PRESS_RELEASE_TYPE), None)
            if exhibit is None or not _is_file_name(exhibit.name):
                self._collected.missing.append(f"press release for {_release_date(filing)}")
                continue
            text = html_to_text(self._fetch(filing, exhibit.name))
            self._write("press_release", filing, filing.period_end, names[filing.accession], text + "\n")

    def _executive_changes(self, filings: Sequence[Filing], since: date) -> None:
        changes = [
            f for f in filings
            if f.form == CURRENT_REPORT_FORM and EXECUTIVE_CHANGE_ITEM in f.items.split(",") and f.filed > since
        ]
        names = _dated_names("executive-change", changes)
        for filing in _newest_first(changes):
            text = self._executive_change_text(filing)
            if text is None:
                self._collected.missing.append(f"executive change for {_release_date(filing)}")
                continue
            self._write("executive_change", filing, filing.period_end, names[filing.accession], text + "\n")

    def _executive_change_text(self, filing: Filing) -> str | None:
        if not _is_file_name(filing.primary_document):
            return None
        try:
            return html_to_text(self._fetch(filing, filing.primary_document))
        except (SecUnavailable, MalformedPayload):
            return None

    def _proxy_statement(self, filings: Sequence[Filing]) -> None:
        proxies = _newest_first([f for f in filings if f.form == PROXY_FORM])
        if not proxies:
            self._collected.missing.append("proxy statement")
            return
        proxy = proxies[0]
        text = html_to_text(self._fetch(proxy, proxy.primary_document))
        self._write("proxy_statement", proxy, proxy.period_end, f"proxy-statement-{proxy.filed.isoformat()}.md",
                    text + "\n")

    def _insider_transactions(self, filings: Sequence[Filing], since: date) -> None:
        unreadable = 0
        for filing in filings:
            if filing.form not in OWNERSHIP_FORMS or filing.filed <= since:
                continue
            name = XSL_RENDERING.sub("", filing.primary_document)
            if not _is_file_name(name):
                unreadable += 1
                continue
            source = self._fetch(filing, name)
            try:
                if parse_form4_issuer(source) == self._cik:
                    self._collected.transactions.extend(
                        replace(trade, accession=filing.accession, form=filing.form) for trade in parse_form4(source))
            except MalformedPayload:
                unreadable += 1
        if unreadable:
            self._collected.missing.append(f"{unreadable} insider filings could not be read")

    def _fetch(self, filing: Filing, name: str) -> bytes:
        return self._sec.filing_file(self._cik, filing.accession, name)

    def _write(self, kind: str, filing: Filing, period_end: date | None, name: str, content: str) -> None:
        relative = (self._folder / name).relative_to(self._context.workspace).as_posix()
        self._collected.documents.append(_Document(kind, filing.accession, period_end, relative, content))

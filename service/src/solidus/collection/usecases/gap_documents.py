import hashlib
from contextlib import closing
from datetime import date

from solidus.collection.ports.facade import SecUnavailable, StoreReader
from solidus.collection.usecases.company_documents import MAXIMUM_DOCUMENT_BYTES
from solidus.collection.usecases.context import ServiceContext, documents_folder
from solidus.collection.usecases.documents import ANNUAL_REPORT_FORM, is_file_name
from solidus.kernel.facade import GapEvidence, LineItemValue, MalformedPayload, REGISTRY
from solidus.sources.text.facade import html_to_text

FULL_REPORT = "annual_report_full"


def annual_reports(reader: StoreReader, ticker: str) -> dict[date, str]:
    return {f.period_end: f.accession for f in reader.filings(ticker)
            if f.form == ANNUAL_REPORT_FORM and f.period_end is not None}


def report_path(ticker: str, accession: str) -> str:
    return f"{documents_folder(ticker)}/annual-reports/{accession}.md"


def can_cite_report(value: LineItemValue) -> bool:
    item = REGISTRY[value.line_item]
    return (value.period_type == "FY" and value.status == "unmapped" and not value.expression
            and item.unit == "USD" and bool(item.defaults))


def prepare_gap_documents(context: ServiceContext, ticker: str) -> None:
    with closing(context.read_store()) as reader:
        company = reader.known_company(ticker)
        ends = {v.period_end for v in reader.line_item_values(ticker) if can_cite_report(v)}
        reports = [f for f in reader.filings(ticker) if f.form == ANNUAL_REPORT_FORM and f.period_end in ends]
        saved = {d.path for d in reader.documents(ticker) if d.kind == FULL_REPORT}
    if not company:
        return
    for filing in reports:
        if not is_file_name(filing.primary_document) or not is_file_name(filing.accession):
            continue
        path = report_path(ticker, filing.accession)
        if path in saved and context.files.size(path):
            continue
        try:
            html = context.sec.filing_file(company.company.cik, filing.accession, filing.primary_document)
            text = html_to_text(html)
        except (SecUnavailable, MalformedPayload, OSError):
            context.diagnostics.warning("annual report unavailable for %s, %s", ticker, filing.accession)
            continue
        if not text or len(text.encode()) > MAXIMUM_DOCUMENT_BYTES:
            continue
        with closing(context.store()) as store, store.transaction():
            store.lock_company(ticker)
            context.files.save(path, text)
            store.add_document(ticker, FULL_REPORT, filing.accession, filing.period_end, path)


def current_evidence(context: ServiceContext, store: StoreReader, ticker: str,
                     evidence: list[GapEvidence]) -> tuple[GapEvidence, ...]:
    if not evidence:
        return ()
    paths = {d.path for d in store.documents(ticker) if d.kind == FULL_REPORT}
    hashes = {}
    for path in {e.document for e in evidence} & paths:
        if context.files.resolved(path) != path or not path.startswith(f"{documents_folder(ticker)}/"):
            continue
        try:
            if 0 < (context.files.size(path) or 0) <= MAXIMUM_DOCUMENT_BYTES:
                hashes[path] = hashlib.sha256(context.files.read(path)).hexdigest()
        except OSError:
            continue
    return tuple(e for e in evidence if e.document == report_path(ticker, e.accession)
                 and hashes.get(e.document) == e.document_hash)

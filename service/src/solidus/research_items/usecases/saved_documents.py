from collections.abc import Iterator, Sequence
from contextlib import closing
from dataclasses import asdict
from urllib.parse import urlsplit

from solidus.collection.ports.facade import SecParsing, SecSource, SecUnavailable, Storage, WebSource, WebUnavailable, WorkspaceFiles
from solidus.collection.usecases.facade import documents_folder, is_file_name, PRESS_RELEASE_TYPE
from solidus.figures.facade import ANNUAL
from solidus.kernel.facade import MalformedPayload, StoredDocument, ticker_symbol
from solidus.research_items.ports.facade import DocumentRefused
from solidus.research_items.usecases.passages import (
    bounded,
    MATCH_COUNT_LIMIT,
    matching,
    MAXIMUM_PASSAGE_LIMIT,
    MINIMUM_QUERY_CHARACTERS,
)
from solidus.research_items.usecases.reading import not_loaded

LIST_LIMIT_RANGE = range(1, 201)


class SavedDocumentService:
    def __init__(self, storage: Storage, files: WorkspaceFiles,
                 sec: SecSource | None = None, parser: SecParsing | None = None,
                 web: WebSource | None = None) -> None:
        self._web = web
        self._parser = parser
        self._sec = sec
        self._storage = storage
        self._files = files

    def view_document(self, *, company: str, path: str) -> dict:
        company = ticker_symbol(company)
        documents = self._documents(company)
        _refuse(_unlisted_path(company, documents, path))
        document = next(each for each in documents if each.path == path)
        result = {"url": document.url, "html": None, "fiscal_year": None}
        if document.kind == "web" and document.url and self._web:
            if urlsplit(document.url).path.lower().endswith(".pdf"):
                try:
                    content = self._web.fetch(document.url).content
                except WebUnavailable:
                    return result
                if content.startswith(b"%PDF-"):
                    result["pdf"] = content
            return result
        annual = document.kind.startswith("annual_report_")
        form = {"press_release": PRESS_RELEASE_TYPE, "executive_change": "8-K", "proxy_statement": "DEF 14A"}
        if not is_file_name(document.accession) or not (annual or document.kind in form):
            return result
        with closing(self._storage.open_read_only()) as reader, reader.transaction():
            cik = reader.known_company(company).company.cik
            filing = next((f for f in reader.filings(company) if f.accession == document.accession), None)
            if annual:
                result["fiscal_year"] = next((v.fiscal_year for v in reader.line_item_values(company)
                                              if v.period_type == ANNUAL and v.period_end == document.period_end), None)
        if self._sec is None or self._parser is None:
            return result
        try:
            if filing and document.kind != "press_release":
                name = filing.primary_document
            else:
                index = self._sec.filing_file(cik, document.accession, f"{document.accession}-index.html")
                expected = "10-K" if annual else form[document.kind]
                name = next((d.name for d in self._parser.parse_document_list(index) if d.type == expected), "")
            if is_file_name(name):
                result["url"] = self._sec.filing_url(cik, document.accession, name)
                if name.lower().endswith(".pdf"):
                    content = self._sec.filing_file(cik, document.accession, name)
                    if content.startswith(b"%PDF-"):
                        result["pdf"] = content
                elif name.lower().endswith((".htm", ".html")):
                    result["html"] = self._parser.filing_html(self._sec.filing_file(cik, document.accession, name))
        except (SecUnavailable, MalformedPayload):
            pass
        return result

    def list_documents(self, *, company: str, kind: str | None, limit: int, offset: int) -> dict:
        company = ticker_symbol(company)
        documents = self._documents(company)
        _refuse(_unknown_kind(company, documents, kind))
        matched = [each for each in documents if kind in (None, each.kind)]
        start = max(offset, 0)
        end = start + min(max(limit, LIST_LIMIT_RANGE.start), LIST_LIMIT_RANGE[-1])
        return {"documents": [self._listed(each) for each in matched[start:end]], "more": max(len(matched) - end, 0)}

    def search_documents(self, *, company: str, query: str, kind: str | None, path: str | None,
                         limit: int, offset: int) -> dict:
        company = ticker_symbol(company)
        documents = self._documents(company)
        reasons = _unknown_kind(company, documents, kind)
        if len(" ".join(query.split())) < MINIMUM_QUERY_CHARACTERS:
            reasons.append("query must be at least three characters")
        if path is not None:
            reasons += _unlisted_path(company, documents, path)
        _refuse(reasons)
        searched = [each for each in documents if kind in (None, each.kind) and path in (None, each.path)]
        size = min(max(limit, 1), MAXIMUM_PASSAGE_LIMIT)
        passages, beyond = [], 0
        for position, passage in enumerate(self._passages(searched, query, asked=path)):
            if position < offset:
                continue
            if len(passages) < size:
                passages.append(passage)
                continue
            beyond += 1
            if beyond == MATCH_COUNT_LIMIT:
                break
        return {"passages": passages,
                "more": f"at least {beyond}" if beyond == MATCH_COUNT_LIMIT else beyond}

    def read_document(self, *, company: str, path: str, from_line: int, to_line: int | None) -> dict:
        company = ticker_symbol(company)
        reasons = _unlisted_path(company, self._documents(company), path)
        lines = None if reasons else self._lines(path)
        if not reasons and lines is None:
            reasons.append(_missing_file(path))
        if from_line < 1 or (to_line is not None and to_line < from_line):
            reasons.append("from_line must be 1 or more, and to_line must not be below from_line")
        _refuse(reasons)
        if from_line > len(lines):
            _refuse([f"from_line {from_line} is past the end of {path}, which has {len(lines)} lines"])
        excerpt = bounded(lines, from_line, to_line)
        return {
            "path": path,
            "from_line": excerpt.from_line,
            "to_line": excerpt.to_line,
            "total_lines": len(lines),
            "lines": [{"line": each.number, "text": each.text, "cut": each.cut} for each in excerpt.lines],
            "left_out": excerpt.left_out,
        }

    def _documents(self, company: str) -> list[StoredDocument]:
        with closing(self._storage.open_read_only()) as reader, reader.transaction():
            if reader.known_company(company) is None:
                raise not_loaded(company)
            rows = reader.documents(company)
        folder = self._files.resolved(documents_folder(company))
        return [each for each in rows if (self._files.resolved(each.path) or "").startswith(f"{folder}/")]

    def _lines(self, path: str) -> list[str] | None:
        try:
            content = self._files.read(path)
        except FileNotFoundError:
            return None
        return content.decode("utf-8", errors="replace").splitlines()

    def _listed(self, document: StoredDocument) -> dict:
        lines = self._lines(document.path)
        return {
            "path": document.path,
            "kind": document.kind,
            "period_end": None if document.period_end is None else document.period_end.isoformat(),
            "url": document.url,
            "saved_at": None if document.saved_at is None else document.saved_at.isoformat(),
            "lines": None if lines is None else len(lines),
        }

    def _passages(self, documents: Sequence[StoredDocument], query: str, *, asked: str | None) -> Iterator[dict]:
        for document in documents:
            lines = self._lines(document.path)
            if lines is None:
                _refuse([] if asked is None else [_missing_file(document.path)])
                continue
            for passage in matching(lines, query):
                yield {"path": document.path, **asdict(passage)}


def _refuse(reasons: list[str]) -> None:
    if reasons:
        raise DocumentRefused(reasons)


def _unknown_kind(company: str, documents: Sequence[StoredDocument], kind: str | None) -> list[str]:
    kinds = sorted({each.kind for each in documents})
    if kind is None or kind in kinds:
        return []
    if not kinds:
        return [f"{company} has no saved documents; collect them with collect_documents"]
    return [f"kind {kind} is not a kind of {company}'s documents; use one of {', '.join(kinds)}"]


def _unlisted_path(company: str, documents: Sequence[StoredDocument], path: str) -> list[str]:
    if any(each.path == path for each in documents):
        return []
    return [f"path {path} is not a saved document of {company}; list them with list_documents"]


def _missing_file(path: str) -> str:
    return f"{path} is listed but its file is missing; collect the documents again with collect_documents"

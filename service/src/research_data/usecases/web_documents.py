import os
import re
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from research_data.domain.errors import MalformedPayload
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.fetch.web_source import WebPage, WebUnavailable
from research_data.parse.html_text import html_to_text
from research_data.parse.pdf_text import pdf_to_text
from research_data.store.sqlite_store import DatabaseBusy, SchemaMismatch
from research_data.usecases.context import ServiceContext

WEB_KIND = "web"
SAVED_FILE_MODE = 0o644
MINIMUM_WORDS = 50
PLAIN_FILE_NAME = re.compile(r"[A-Za-z0-9.\-]+")
PDF_TYPE = "application/pdf"
PDF_SIGNATURE = b"%PDF"
HTML_TYPES = frozenset({"text/html", "application/xhtml+xml"})
PLAIN_TEXT_TYPE = "text/plain"
DEFAULT_CHARSET = "utf-8"
_TEXT_ARGUMENTS = ("subject", "ticker", "url", "name")


class _Refused(Exception):
    pass


def save_web_document(context: ServiceContext, *, subject: str, ticker: str, url: str, name: str) -> dict:
    arguments = locals()
    try:
        _check_text(arguments)
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
        if PLAIN_FILE_NAME.fullmatch(name) is None:
            raise _Refused("name must be a plain file name of letters, digits, dots and dashes")
        if not context.has_database(subject):
            raise _Refused(f"{subject} has not been collected")
        page = context.web.fetch(url)
        text = _text_of(page)
    except (InvalidTicker, WebUnavailable, _Refused) as refusal:
        return _refused(str(refusal))
    words = len(text.split())
    if words < MINIMUM_WORDS:
        return _refused("the page holds almost no text")
    path = context.documents_dir(subject, ticker) / WEB_KIND / f"{name}.md"
    stored_path = path.relative_to(context.workspace).as_posix()
    try:
        with closing(context.store(subject)) as store:
            path.parent.mkdir(parents=True, exist_ok=True)
            with _written_beside(path, text) as draft, store.transaction():
                store.add_document(ticker, WEB_KIND, "", None, stored_path, url=page.url, saved_at=context.now())
                draft.replace(path)
            store.compact()
    except (SchemaMismatch, DatabaseBusy, OSError) as error:
        return _refused(str(error))
    return {"saved": True, "reason": None, "path": stored_path, "words": words}


@contextmanager
def _written_beside(path: Path, text: str) -> Iterator[Path]:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.",
                                     suffix=".partial", delete=False) as file:
        file.write(text)
    draft = Path(file.name)
    os.chmod(draft, SAVED_FILE_MODE)
    try:
        yield draft
    finally:
        draft.unlink(missing_ok=True)


def _refused(reason: str) -> dict:
    return {"saved": False, "reason": reason, "path": None, "words": 0}


def _check_text(arguments: dict) -> None:
    for name in _TEXT_ARGUMENTS:
        if not isinstance(arguments[name], str):
            raise _Refused(f"{name} must be text")


def _text_of(page: WebPage) -> str:
    media_type, *parameters = (part.strip() for part in page.content_type.split(";"))
    media_type = media_type.lower()
    if media_type == PDF_TYPE or page.content.startswith(PDF_SIGNATURE):
        try:
            return pdf_to_text(page.content)
        except MalformedPayload as error:
            raise _Refused(str(error)) from None
    if media_type in HTML_TYPES:
        return html_to_text(page.content)
    if media_type == PLAIN_TEXT_TYPE:
        return "\n".join(_decoded(page.content, _charset(parameters)).splitlines())
    raise _Refused("the page is not text or a PDF")


def _charset(parameters: list[str]) -> str:
    for parameter in parameters:
        name, _, value = parameter.partition("=")
        if name.strip().lower() == "charset" and value.strip(' "'):
            return value.strip(' "')
    return DEFAULT_CHARSET


def _decoded(content: bytes, charset: str) -> str:
    try:
        return content.decode(charset, errors="replace")
    except LookupError:
        return content.decode(DEFAULT_CHARSET, errors="replace")

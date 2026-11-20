import re

from lxml import etree
from lxml import html as lxml_html

DROPPED = frozenset({"head", "title", "script", "style", "ix:header"})
BLOCKS = frozenset({
    "address", "article", "aside", "blockquote", "body", "br", "caption", "center", "dd", "div", "dl", "dt",
    "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main",
    "nav", "ol", "p", "pre", "section", "ul",
})
CELL_SEPARATOR = " | "
EDGAR_WRAPPER = re.compile(rb"<text>", re.I)
HTML_START = re.compile(rb"<html", re.I)


class _Paragraphs:
    def __init__(self) -> None:
        self.texts: list[str] = []
        self._pieces: list[str] = []

    def add(self, text: str | None) -> None:
        if text:
            self._pieces.append(text)

    def end(self) -> None:
        text = _collapse("".join(self._pieces))
        self._pieces = []
        if text:
            self.texts.append(text)

    def add_whole(self, text: str) -> None:
        self.end()
        if text:
            self.texts.append(text)


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _parser(html: bytes) -> lxml_html.HTMLParser:
    try:
        html.decode("utf-8")
    except UnicodeDecodeError:
        return lxml_html.HTMLParser()
    return lxml_html.HTMLParser(encoding="utf-8")


def html_to_text(html: bytes) -> str:
    html = _without_edgar_wrapper(html)
    try:
        document = lxml_html.document_fromstring(html, parser=_parser(html))
    except etree.ParserError:
        return ""
    body = document.find("body")
    return "\n\n".join(_paragraphs(document if body is None else body))


def _without_edgar_wrapper(html: bytes) -> bytes:
    start = HTML_START.search(html)
    if start is None or EDGAR_WRAPPER.search(html, 0, start.start()) is None:
        return html
    return html[start.start():]


def _paragraphs(element: etree._Element) -> list[str]:
    paragraphs = _Paragraphs()
    _walk(element, paragraphs)
    paragraphs.end()
    return paragraphs.texts


def _walk(element: etree._Element, paragraphs: _Paragraphs) -> None:
    tag = element.tag
    if tag in DROPPED:
        return
    if tag == "table":
        paragraphs.add_whole(_table_text(element))
        return
    is_block = tag in BLOCKS
    if is_block:
        paragraphs.end()
    paragraphs.add(element.text)
    for child in element:
        if isinstance(child.tag, str):
            _walk(child, paragraphs)
        paragraphs.add(child.tail)
    if is_block:
        paragraphs.end()


def _table_text(table: etree._Element) -> str:
    rows = (row for row in table.iter("tr") if next(row.iterancestors("table")) is table)
    lines = (_row_text(row) for row in rows)
    return "\n".join(line for line in lines if line)


def _row_text(row: etree._Element) -> str:
    cells = (" ".join(_paragraphs(cell)) for cell in row.iterchildren("td", "th"))
    return CELL_SEPARATOR.join(cell for cell in cells if cell)

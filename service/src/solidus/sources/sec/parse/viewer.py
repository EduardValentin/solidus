from lxml import etree, html

from solidus.sources.sec.parse.annual_report import NOTES_HEADING, SECTION_HEADINGS

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body { margin: auto; max-width: 62rem; padding: 1rem; color: #171717; background: white; overflow-wrap: anywhere }
table { max-width: 100%; overflow-wrap: normal }
body :is(div, p, section, article, header, footer, center, pre):not(table *) {
    box-sizing: border-box; max-width: 100% !important; min-width: 0 !important;
}
.filing-table { overflow-x: auto }
:target { scroll-margin-top: 1rem }
@media (max-width: 40rem) {
    body { padding: .75rem; -webkit-text-size-adjust: 100%; text-size-adjust: 100% }
    p:not(table *) { margin-inline: 0 !important }
    :is(p, div, span):not(table *) { font-size: max(1rem, 1em) !important; line-height: 1.5 !important; text-align: start !important }
}
</style></head>"""
LAYOUT = frozenset("""
    div span p br hr table thead tbody tfoot tr th td colgroup col caption
    h1 h2 h3 h4 h5 h6 strong b em i u s sup sub small big font a center
    ol ul li dl dt dd blockquote pre section article header footer
""".split())
ATTRIBUTES = frozenset("""
    id class style colspan rowspan align valign width height cellpadding cellspacing border
    face size color bgcolor scope title
""".split())
DROP = frozenset("script style ix:header ix:hidden iframe object embed img form svg math template noscript".split())


def filing_html(content: bytes) -> str | None:
    try:
        try:
            content.decode("utf-8")
            parser = html.HTMLParser(encoding="utf-8")
        except UnicodeDecodeError:
            parser = html.HTMLParser()
        body = html.document_fromstring(content, parser=parser).find("body")
    except etree.ParserError:
        return None
    if body is None:
        return None
    for node in list(body.iterdescendants()):
        if not isinstance(node.tag, str) or node.tag in DROP:
            if node.getparent() is not None:
                node.drop_tree()
            continue
        if node.tag not in LAYOUT:
            node.tag = "span"
        for key, value in list(node.attrib.items()):
            if key == "href" and value.startswith("#") and node.tag == "a":
                continue
            if key not in ATTRIBUTES or (key == "id" and value.startswith("section-")):
                del node.attrib[key]
    if not body.text_content().strip():
        return None
    _mark_sections(body)
    for table in body.xpath(".//table[not(ancestor::table)]"):
        wrapper = html.Element("div", {"class": "filing-table"})
        table.addprevious(wrapper)
        wrapper.append(table)
        wrapper.tail, table.tail = table.tail, None
    body.attrib.clear()
    return PAGE + html.tostring(body, encoding="unicode") + "</html>"


def _mark_sections(body: html.HtmlElement) -> None:
    found = set()
    for node in body.iter("div", "p", "h1", "h2", "h3", "h4", "center", "tr"):
        if node.find(".//div") is not None or node.find(".//p") is not None:
            continue
        text = " ".join(node.text_content().split()).rstrip(".")
        if len(text) > 160 or node.find(".//a[@href]") is not None:
            continue
        section = next((name for name, pattern in SECTION_HEADINGS if pattern.match(text)), None)
        if NOTES_HEADING.fullmatch(text):
            section = "notes"
        if section and section not in found:
            if any(row.find(".//a[@href]") is not None for row in node.iterancestors("tr")):
                continue
            found.add(section)
            if node.get("id"):
                node.addprevious(html.Element("span", id=f"section-{section}"))
            else:
                node.set("id", f"section-{section}")

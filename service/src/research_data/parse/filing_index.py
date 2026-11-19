from dataclasses import dataclass

from lxml import etree
from lxml import html as lxml_html

from research_data.parse.sec_json import MalformedPayload
from research_data.parse.xbrl_instance import parse_xml

SCHEMA_SUFFIX = ".xsd"
LINK_SUFFIXES = ("_cal.xml", "_def.xml", "_lab.xml", "_pre.xml")
NOT_INSTANCES = {"FilingSummary.xml", "defnref.xml"}
DOCUMENT_TABLE_CLASS = "tableFile"
DOCUMENT_COLUMNS = ("Document", "Type", "Description")


class NoStructuredData(LookupError):
    pass


@dataclass(frozen=True)
class FilingFiles:
    instance: str
    presentation: str
    calculation: str | None
    labels: str
    summary: str


@dataclass(frozen=True)
class FilingDocument:
    name: str
    type: str
    description: str


@dataclass(frozen=True)
class StatementRef:
    role: str
    name: str


def _is_instance(name: str) -> bool:
    return (
        name.endswith(".xml")
        and name not in NOT_INSTANCES
        and not name.endswith(LINK_SUFFIXES)
        and not (name.startswith("R") and name[1:-4].isdigit())
    )


def _structure_file(names: list[str], suffix: str, stem: str) -> str | None:
    matches = sorted(name for name in names if name.endswith(suffix))
    if f"{stem}{suffix}" in matches:
        return f"{stem}{suffix}"
    return matches[0] if matches else None


def locate_files(index: dict) -> FilingFiles:
    items = index.get("directory", {}).get("item", [])
    if any(not isinstance(item, dict) or "name" not in item for item in items):
        raise MalformedPayload("filing index payload is missing name")
    names = [item["name"] for item in items]
    instances = [n for n in names if _is_instance(n)]
    if not instances:
        raise NoStructuredData("no XBRL instance file in the filing folder")
    stem = instances[0].removesuffix("_htm.xml").removesuffix(".xml")
    found = {suffix: _structure_file(names, suffix, stem) for suffix in ("_pre.xml", "_cal.xml", "_lab.xml")}
    schema = _structure_file(names, SCHEMA_SUFFIX, stem)
    if schema is not None and (found["_pre.xml"] is None or found["_lab.xml"] is None):
        found = {suffix: name or schema for suffix, name in found.items()}
    for suffix in ("_pre.xml", "_lab.xml"):
        if found[suffix] is None:
            raise NoStructuredData(f"no {suffix} file in the filing folder")
    if "FilingSummary.xml" not in names:
        raise NoStructuredData("FilingSummary.xml is missing from the filing folder")
    return FilingFiles(
        instance=instances[0],
        presentation=found["_pre.xml"],
        calculation=found["_cal.xml"],
        labels=found["_lab.xml"],
        summary="FilingSummary.xml",
    )


def parse_summary(xml: bytes) -> list[StatementRef]:
    return [
        StatementRef(report.findtext("Role"), report.findtext("ShortName"))
        for report in parse_xml(xml).iter("Report")
        if report.findtext("MenuCategory") == "Statements"
    ]


def parse_document_list(index_html: bytes) -> list[FilingDocument]:
    """<accession>-index.html: tables of class tableFile, a header row then one row per document.
    Document: the file name, as link text; an inline XBRL document adds an iXBRL marker after the link
    Type: the document type, such as 8-K or EX-99.1; blank for the complete submission text file
    Description: free text, often blank
    (Seq and Size are not read)
    """
    try:
        page = lxml_html.document_fromstring(index_html)
    except etree.ParserError:
        raise MalformedPayload("filing index page is empty") from None
    return [document for table in page.find_class(DOCUMENT_TABLE_CLASS) for document in _documents(table)]


def _documents(table: etree._Element) -> list[FilingDocument]:
    header, *rows = table.iter("tr")
    titles = [_cell_text(cell) for cell in header.iterchildren("th", "td")]
    if any(column not in titles for column in DOCUMENT_COLUMNS):
        raise MalformedPayload("filing index page has a document table without Document, Type and Description")
    position = {column: titles.index(column) for column in DOCUMENT_COLUMNS}
    documents = []
    for row in rows:
        cells = list(row.iterchildren("td"))
        if len(cells) != len(titles):
            raise MalformedPayload("filing index page has a document row of the wrong width")
        document_cell = cells[position["Document"]]
        link = document_cell.find(".//a")
        documents.append(FilingDocument(
            name=_cell_text(document_cell if link is None else link),
            type=_cell_text(cells[position["Type"]]),
            description=_cell_text(cells[position["Description"]]),
        ))
    return documents


def _cell_text(element: etree._Element) -> str:
    return " ".join(element.text_content().split())

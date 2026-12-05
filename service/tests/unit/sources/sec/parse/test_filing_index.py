from pathlib import Path

import pytest

from solidus.collection.ports.facade import FilingDocument, NoStructuredData
from solidus.sources.sec.parse.filing_index import (
    locate_files,
    parse_document_list,
    parse_summary,
)
from solidus.kernel.errors import MalformedPayload


INDEX_HTML = (Path(__file__).parents[4] / "fixtures" / "documents"
              / "0000320187-26-000076-index.html").read_bytes()


def _index(*names):
    return {"directory": {"item": [{"name": n} for n in names]}}


def test_instance_file_is_found_for_new_and_old_naming():
    new = _index("FilingSummary.xml", "nke-20260531_htm.xml", "nke-20260531_pre.xml",
                 "nke-20260531_cal.xml", "nke-20260531_lab.xml", "nke-20260531_def.xml", "R3.htm")
    assert locate_files(new).instance == "nke-20260531_htm.xml"
    old = _index("FilingSummary.xml", "defnref.xml", "R1.xml", "nke-20100531.xml",
                 "nke-20100531_pre.xml", "nke-20100531_cal.xml", "nke-20100531_lab.xml")
    assert locate_files(old).instance == "nke-20100531.xml"


def test_a_folder_without_structured_data_is_reported():
    with pytest.raises(NoStructuredData):
        locate_files(_index("d10k.htm"))


def test_every_file_role_is_located():
    files = locate_files(_index("FilingSummary.xml", "a_htm.xml", "a_pre.xml", "a_cal.xml", "a_lab.xml"))
    assert (files.presentation, files.calculation, files.labels, files.summary) == (
        "a_pre.xml", "a_cal.xml", "a_lab.xml", "FilingSummary.xml")


def test_calculation_file_is_optional():
    files = locate_files(_index("FilingSummary.xml", "a_htm.xml", "a_pre.xml", "a_lab.xml"))
    assert files.calculation is None


def test_summary_lists_only_primary_statements(mini_summary):
    assert [s.name for s in parse_summary(mini_summary)] == ["STATEMENTS OF INCOME", "BALANCE SHEETS"]


@pytest.mark.parametrize("missing", ["a_pre.xml", "a_lab.xml", "FilingSummary.xml"])
def test_a_folder_missing_a_required_file_is_reported(missing):
    names = [n for n in ("FilingSummary.xml", "a_htm.xml", "a_pre.xml", "a_cal.xml", "a_lab.xml") if n != missing]
    with pytest.raises(NoStructuredData):
        locate_files(_index(*names))


def test_structure_files_are_found_by_suffix_when_their_stem_differs_from_the_instance():
    files = locate_files(_index("FilingSummary.xml", "nke-20200531_cal.xml", "nke-20200531_def.xml",
                                "nke-20200531_lab.xml", "nke-20200531_pre.xml", "nke-531202010k_htm.xml"))
    assert (files.instance, files.presentation, files.calculation, files.labels, files.summary) == (
        "nke-531202010k_htm.xml", "nke-20200531_pre.xml", "nke-20200531_cal.xml", "nke-20200531_lab.xml",
        "FilingSummary.xml")


def test_a_structure_file_sharing_the_instance_stem_is_preferred():
    files = locate_files(_index("FilingSummary.xml", "a_htm.xml", "a_lab.xml", "a_pre.xml", "z_pre.xml",
                                "b_lab.xml", "c_pre.xml"))
    assert (files.presentation, files.labels) == ("a_pre.xml", "a_lab.xml")
    files = locate_files(_index("FilingSummary.xml", "a_htm.xml", "c_pre.xml", "b_pre.xml", "x_lab.xml"))
    assert files.presentation == "b_pre.xml"


def test_an_index_entry_without_a_name_is_malformed():
    index = {"directory": {"item": [{"name": "a_htm.xml"}, {"type": "text.gif"}]}}
    with pytest.raises(MalformedPayload, match="filing index payload is missing name"):
        locate_files(index)


def test_press_release_exhibit_is_found_by_type():
    documents = parse_document_list(INDEX_HTML)
    assert next(d.name for d in documents if d.type == "EX-99.1") == "q4fy26exhibit991er.htm"


def test_every_listed_document_is_read_with_its_description():
    documents = parse_document_list(INDEX_HTML)
    assert documents[0] == FilingDocument("nke-20260630.htm", "8-K", "8-K")
    assert FilingDocument("nke-20260630_lab.xml", "EX-101.LAB", "XBRL TAXONOMY EXTENSION LABEL LINKBASE DOCUMENT") \
        in documents
    assert FilingDocument("0000320187-26-000076.txt", "", "Complete submission text file") in documents
    assert len(documents) == 9


def test_a_page_without_a_document_table_lists_nothing():
    assert parse_document_list(b"<html><body><p>Not found</p></body></html>") == []


def test_linkbases_embedded_in_the_schema_file_are_located():
    files = locate_files(_index("0001193125-26-323660-xbrl.zip", "FilingSummary.xml", "MetaLinks.json",
                                "msft-20260630.xsd", "msft-20260630_htm.xml"))
    assert (files.instance, files.presentation, files.labels, files.calculation, files.summary) == (
        "msft-20260630_htm.xml", "msft-20260630.xsd", "msft-20260630.xsd", "msft-20260630.xsd",
        "FilingSummary.xml")


def test_separate_linkbase_files_are_preferred_to_the_schema_file():
    files = locate_files(_index("FilingSummary.xml", "a_htm.xml", "a.xsd", "a_pre.xml", "a_cal.xml", "a_lab.xml"))
    assert (files.presentation, files.labels, files.calculation) == ("a_pre.xml", "a_lab.xml", "a_cal.xml")


def test_the_schema_file_sharing_the_instance_stem_is_preferred():
    files = locate_files(_index("FilingSummary.xml", "b_htm.xml", "a.xsd", "b.xsd", "c.xsd"))
    assert files.presentation == "b.xsd"
    assert locate_files(_index("FilingSummary.xml", "b_htm.xml", "c.xsd", "a.xsd")).presentation == "a.xsd"


def test_a_folder_without_linkbases_or_schema_is_reported():
    with pytest.raises(NoStructuredData):
        locate_files(_index("FilingSummary.xml", "a_htm.xml"))


def test_the_schema_file_supplies_a_missing_calculation_file():
    files = locate_files(_index("FilingSummary.xml", "MetaLinks.json", "msft-20260630.xsd", "msft-20260630_htm.xml",
                                "msft-20260630_lab.xml", "msft-20260630_pre.xml"))
    assert (files.presentation, files.labels, files.calculation) == (
        "msft-20260630_pre.xml", "msft-20260630_lab.xml", "msft-20260630.xsd")

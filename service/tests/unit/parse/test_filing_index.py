import pytest

from research_data.parse.filing_index import NoStructuredData, locate_files, parse_summary
from research_data.parse.sec_json import MalformedPayload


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

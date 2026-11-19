import pytest

from research_data.parse.filing_index import NoStructuredData, locate_files, parse_summary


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

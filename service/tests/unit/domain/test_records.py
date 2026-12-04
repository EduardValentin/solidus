from dataclasses import fields

import pytest

from research_data.domain.records import CollectedCompany, LineItemMapping


def mapping(start, end):
    return LineItemMapping("revenue", "us-gaap:Revenues", start, end, "agent")


@pytest.mark.parametrize("removed, remains", [
    (mapping(2025, None), [mapping(None, 2024)]),
    (mapping(2020, 2022), [mapping(None, 2019), mapping(2023, None)]),
    (mapping(None, None), []),
    (mapping(2030, None), [mapping(None, 2029)]),
])
def test_removing_another_mappings_years_leaves_what_is_outside_them(removed, remains):
    assert mapping(None, None).without_years_of(removed) == remains


def test_a_mapping_outside_the_removed_years_is_kept_whole():
    assert mapping(2010, 2015).without_years_of(mapping(2020, None)) == [mapping(2010, 2015)]


def test_a_collected_company_carries_no_role():
    assert [field.name for field in fields(CollectedCompany)] == ["company", "collected_at"]

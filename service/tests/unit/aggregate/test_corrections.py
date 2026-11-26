from operator import attrgetter

from research_data.aggregate.corrections import with_extra
from research_data.domain.records import Breakdown, BreakdownMember, LineItemMapping


def mapping(line_item, expression, year_from, year_to):
    return LineItemMapping(line_item, expression, year_from, year_to, "agent")


def breakdown(name, label, year_from, year_to):
    return Breakdown(name, "revenue", (BreakdownMember(label, ("x:Member",)),), year_from, year_to)


def test_a_new_mapping_takes_over_the_years_it_overlaps_and_keeps_both_ends_of_an_older_one():
    saved = [mapping("revenue", "old", None, None)]
    merged = with_extra(saved, [mapping("revenue", "new", 2022, 2024)], attrgetter("line_item"))
    assert [(m.expression, m.fiscal_year_from, m.fiscal_year_to) for m in merged] == [
        ("old", None, 2021), ("old", 2025, None), ("new", 2022, 2024)]


def test_a_mapping_covering_another_entirely_replaces_it():
    merged = with_extra([mapping("revenue", "old", 2020, 2022)], [mapping("revenue", "new", None, None)],
                        attrgetter("line_item"))
    assert [m.expression for m in merged] == ["new"]


def test_mappings_of_other_line_items_and_disjoint_years_are_kept_in_place():
    saved = [mapping("net_income", "b", None, None), mapping("revenue", "early", None, 2019),
             mapping("revenue", "old", 2020, 2022)]
    merged = with_extra(saved, [mapping("revenue", "new", 2021, 2023)], attrgetter("line_item"))
    assert [(m.expression, m.fiscal_year_to) for m in merged] == [
        ("b", None), ("early", 2019), ("old", 2020), ("new", 2023)]


def test_a_new_breakdown_replaces_only_the_years_of_the_same_name():
    saved = [breakdown("regions", "Europe", None, None), breakdown("segments", "Old", None, None)]
    merged = with_extra(saved, [breakdown("segments", "New", 2022, None)], attrgetter("name"))
    assert [(b.name, b.members[0].name, b.fiscal_year_from, b.fiscal_year_to) for b in merged] == [
        ("regions", "Europe", None, None), ("segments", "Old", None, 2021), ("segments", "New", 2022, None)]


def test_nothing_extra_leaves_the_saved_ones_as_they_are():
    saved = [mapping("revenue", "old", None, None)]
    assert with_extra(saved, [], attrgetter("line_item")) == saved

from datetime import date

from research_data.aggregate.segments import segment_figures
from research_data.domain.records import InstanceFact, Period

YEAR = Period(date(2025, 1, 1), date(2025, 12, 31))


def test_segment_figures_use_the_companys_member_labels(mini_facts, mini_labels):
    figures = segment_figures(mini_facts, mini_labels)
    assert {(f.member_label, f.value) for f in figures if f.period.end.year == 2025} == {("North", 700.0), ("South", 300.0)}


def test_the_member_suffix_is_removed_from_labels():
    fact = InstanceFact("us-gaap:Revenues", "USD", YEAR, 5.0, (("srt:StatementGeographicalAxis", "country:US"),))
    [figure] = segment_figures([fact], {"country:US": "United States [Member]"})
    assert (figure.axis, figure.member, figure.member_label) == ("srt:StatementGeographicalAxis", "country:US", "United States")


def test_an_unlabelled_member_uses_its_name():
    fact = InstanceFact("us-gaap:Revenues", "USD", YEAR, 5.0, (("srt:ProductOrServiceAxis", "mini:WidgetMember"),))
    assert segment_figures([fact], {})[0].member_label == "mini:WidgetMember"


def test_other_axes_and_multi_dimension_facts_are_ignored():
    other = InstanceFact("us-gaap:Revenues", "USD", YEAR, 1.0, (("us-gaap:StatementClassOfStockAxis", "x"),))
    pair = InstanceFact("us-gaap:Revenues", "USD", YEAR, 1.0, (
        ("us-gaap:StatementBusinessSegmentsAxis", "a"), ("srt:ProductOrServiceAxis", "b")))
    plain = InstanceFact("us-gaap:Revenues", "USD", YEAR, 1.0, ())
    assert segment_figures([other, pair, plain], {}) == []

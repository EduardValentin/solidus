from datetime import date

from solidus.figures.segments import segment_figures
from solidus.kernel.records import InstanceFact, Period

YEAR = Period(date(2025, 1, 1), date(2025, 12, 31))


def test_segment_figures_use_the_companys_member_labels(mini_facts, mini_labels):
    figures = segment_figures(mini_facts, mini_labels)
    assert {(f.member_labels, f.value) for f in figures if f.period.end.year == 2025} == {(("North",), 700.0), (("South",), 300.0)}


SEG = "us-gaap:StatementBusinessSegmentsAxis"
CONS = "us-gaap:ConsolidationItemsAxis"


def fact(dimensions, value=1.0, period=YEAR, unit="USD", concept="us-gaap:Revenues"):
    return InstanceFact(concept, unit, period, value, tuple(dimensions))


def test_the_member_suffix_is_removed_and_labels_resolved():
    f = fact((("srt:StatementGeographicalAxis", "country:US"),))
    labels = {"country:US": "United States [Member]", "us-gaap:Revenues": "Revenues"}
    [figure] = segment_figures([f], labels)
    assert figure.dimensions == (("srt:StatementGeographicalAxis", "country:US", "United States"),)
    assert figure.concept_label == "Revenues"


def test_unlabelled_names_fall_back_to_the_names():
    [figure] = segment_figures([fact((("srt:ProductOrServiceAxis", "mini:WidgetMember"),))], {})
    assert figure.member_labels == ("mini:WidgetMember",)
    assert figure.concept_label == "us-gaap:Revenues"


def test_the_operating_segments_marker_is_dropped():
    [figure] = segment_figures([fact(((CONS, "us-gaap:OperatingSegmentsMember"), (SEG, "n:A")))], {})
    assert figure.dimensions == ((SEG, "n:A", "n:A"),)


def test_other_consolidation_members_are_kept():
    [figure] = segment_figures([fact(((CONS, "us-gaap:MaterialReconcilingItemsMember"), (SEG, "n:A")))], {})
    assert [axis for axis, _, _ in figure.dimensions] == [CONS, SEG]


def test_three_dimensions_keep_two_after_the_marker_is_dropped():
    f = fact(((CONS, "us-gaap:OperatingSegmentsMember"), (SEG, "n:A"), ("srt:SubsegmentsAxis", "n:B")))
    [figure] = segment_figures([f], {})
    assert len(figure.dimensions) == 2


def test_duplicates_collapse_to_one_figure():
    f = fact(((SEG, "n:A"),))
    assert len(segment_figures([f, f], {})) == 1


def test_instant_and_non_usd_facts_are_excluded():
    instant = fact(((SEG, "n:A"),), period=Period(None, date(2025, 12, 31)))
    shares = fact(((SEG, "n:A"),), unit="shares")
    assert segment_figures([instant, shares], {}) == []


def test_unknown_revenue_dimensions_are_preserved_to_avoid_false_absences():
    dimensions = (("issuer:OtherAxis", "x"),)
    rows = segment_figures([fact(dimensions), fact(dimensions, concept="us-gaap:Assets"), fact(())], {})
    assert [row.dimensions for row in rows] == [(("issuer:OtherAxis", "x", "x"),)]


def test_a_fact_on_the_sales_channel_axis_alone_is_kept():
    [figure] = segment_figures([fact((("us-gaap:ContractWithCustomerSalesChannelAxis", "n:Online"),))], {})
    assert figure.member_labels == ("n:Online",)

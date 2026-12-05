from datetime import date

import pytest

from solidus.figures.breakdowns import (
    AnnualReportSegments,
    apply_breakdowns,
    breakdown_figures,
    member_labels,
    reconciliation_failures,
)
from solidus.kernel.records import Breakdown, BreakdownMember, Period, SegmentFigure

AXIS = "us-gaap:StatementBusinessSegmentsAxis"
REVENUE = "us-gaap:Revenues"
END_2026, END_2025 = date(2026, 5, 31), date(2025, 5, 31)
NIKE = {("nke:NIKEBrandMember",): 45_222e6, ("nke:ConverseSegmentMember",): 1_174e6,
        ("us-gaap:CorporateNonSegmentMember",): 2e6}
PRIOR = {("nke:NIKEBrandMember",): 44_436e6}


def figure(tags, value, end=END_2026, days=365, concept=REVENUE, labels=None):
    labels = labels or tags
    dimensions = tuple((AXIS, t, l) for t, l in zip(tags, labels))
    return SegmentFigure(concept, "Revenues", dimensions, Period(date.fromordinal(end.toordinal() - days), end), value)


def report(values=NIKE, prior=PRIOR, total=46_398e6, year=2026, extra=(), concepts=(REVENUE,)):
    figures = [figure(t, v) for t, v in values.items()]
    figures += [figure(t, v, end=END_2025) for t, v in prior.items()]
    return AnnualReportSegments(year, END_2026, END_2025, total, frozenset(concepts), [*figures, *extra])


def breakdown(members=None, year_from=None, year_to=None):
    members = members or [("NIKE Brand", ("nke:NIKEBrandMember",)), ("Converse", ("nke:ConverseSegmentMember",)),
                          ("Corporate", ("us-gaap:CorporateNonSegmentMember",))]
    return Breakdown("segments", "revenue", tuple(BreakdownMember(n, t) for n, t in members), year_from, year_to)


def test_members_take_their_value_share_and_growth_from_one_annual_report():
    nike = breakdown_figures(breakdown(), [report()])[0]
    assert nike.member == "NIKE Brand" and nike.position == 0 and nike.fiscal_year == 2026
    assert nike.period_end == END_2026
    assert nike.value == 45_222e6
    assert nike.share_pct == pytest.approx(97.465, abs=0.001)
    assert nike.growth_pct == pytest.approx(1.769, abs=0.001)


def test_a_member_without_a_prior_value_has_no_growth():
    converse = breakdown_figures(breakdown(), [report()])[1]
    assert converse.value == 1_174e6 and converse.growth_pct is None


@pytest.mark.parametrize("later, prior", [(-42e6, 27e6), (0.0, 27e6), (27e6, 0.0), (27e6, -42e6)])
def test_a_member_has_no_growth_when_either_year_is_zero_or_negative(later, prior):
    corporate = breakdown_figures(breakdown(), [report(values={("us-gaap:CorporateNonSegmentMember",): later},
                                                       prior={("us-gaap:CorporateNonSegmentMember",): prior})])[2]
    assert corporate.value == later and corporate.growth_pct is None


def test_a_breakdown_that_adds_up_has_no_failures():
    reports = [report()]
    assert reconciliation_failures(breakdown(), breakdown_figures(breakdown(), reports), reports) == {}


def test_members_that_do_not_add_up_fail_with_both_sums():
    b = breakdown([("NIKE Brand", ("nke:NIKEBrandMember",)), ("Corporate", ("us-gaap:CorporateNonSegmentMember",))])
    reports = [report()]
    assert reconciliation_failures(b, breakdown_figures(b, reports), reports) == {
        2026: "members add up to 45,224 against revenue of 46,398 in 2026 (millions)"}


def test_a_difference_within_a_tenth_of_a_percent_passes():
    reports = [report(total=46_398e6 + 40e6)]
    assert reconciliation_failures(breakdown(), breakdown_figures(breakdown(), reports), reports) == {}


def test_a_missing_total_fails():
    reports = [report(total=None)]
    assert reconciliation_failures(breakdown(), breakdown_figures(breakdown(), reports), reports) == {
        2026: "revenue has no value in 2026"}


def test_a_member_missing_in_one_year_is_empty_and_the_rest_must_still_add_up():
    values = {k: v for k, v in NIKE.items() if k != ("nke:ConverseSegmentMember",)}
    reports = [report(values=values, total=45_224e6)]
    figures = breakdown_figures(breakdown(), reports)
    converse = next(f for f in figures if f.member == "Converse")
    assert (converse.value, converse.share_pct, converse.growth_pct) == (None, None, None)
    assert reconciliation_failures(breakdown(), figures, reports) == {}


def test_a_year_where_no_member_has_a_value_fails():
    reports = [report(values={})]
    failures = reconciliation_failures(breakdown(), breakdown_figures(breakdown(), reports), reports)
    assert set(failures) == {2026} and "no member" in failures[2026]


def test_a_figure_for_a_quarter_or_another_concept_is_ignored():
    extra = [figure(("nke:NIKEBrandMember",), 1.0, days=91),
             figure(("nke:NIKEBrandMember",), 2.0, concept="us-gaap:CostOfRevenue")]
    nike = breakdown_figures(breakdown(), [report(extra=extra)])[0]
    assert nike.value == 45_222e6


def test_a_member_matches_its_tags_in_any_order():
    first = figure(("a:XMember", "b:YMember"), 10.0)
    r = AnnualReportSegments(2026, END_2026, END_2025, 10.0, frozenset([REVENUE]), [first])
    b = breakdown([("XY", ("b:YMember", "a:XMember"))])
    assert breakdown_figures(b, [r])[0].value == 10.0


def test_a_figure_with_extra_tags_does_not_match():
    extra = [figure(("nke:NIKEBrandMember", "x:OtherMember"), 5.0)]
    assert breakdown_figures(breakdown(), [report(extra=extra)])[0].value == 45_222e6


def test_years_outside_the_range_produce_no_figures():
    reports = [report(year=2026), report(year=2025)]
    assert {f.fiscal_year for f in breakdown_figures(breakdown(year_from=2026), reports)} == {2026}
    assert set(reconciliation_failures(breakdown(year_from=2027), [], reports)) == set()


def test_member_labels_show_the_companys_wording():
    r = AnnualReportSegments(2026, END_2026, END_2025, 1.0, frozenset([REVENUE]), [
        figure(("nke:NIKEBrandMember",), 1.0, labels=("NIKE Brand",)),
        figure(("nke:NIKEBrandMember",), 1.0, concept="us-gaap:CostOfRevenue", labels=("NIKE Brand",)),
        figure(("nke:NIKEBrandMember",), 1.0, end=END_2025, labels=("Nike brand",))])
    labels = member_labels(breakdown([("NIKE Brand", ("nke:NIKEBrandMember",))]), [r])
    assert labels == {"NIKE Brand": "NIKE Brand | Nike brand"}


def test_a_year_that_does_not_reconcile_loses_its_figures_and_fails_its_check():
    balanced, unbalanced = report(), report(total=50_000e6, year=2025)
    applied = apply_breakdowns([breakdown()], {"revenue": [unbalanced, balanced]})
    assert {figure.fiscal_year for figure in applied.figures} == {2026}
    assert set(applied.failures["segments"]) == {2025}
    assert [(c.name, c.fiscal_year, c.status) for c in applied.checks] == [
        ("breakdown:segments", 2025, "fail"), ("breakdown:segments", 2026, "pass")]
    assert applied.checks[1].detail == ""


def test_only_the_years_a_breakdown_covers_are_applied_and_checked():
    applied = apply_breakdowns([breakdown(year_from=2026)], {"revenue": [report(year=2025), report()]})
    assert {figure.fiscal_year for figure in applied.figures} == {2026}
    assert [c.fiscal_year for c in applied.checks] == [2026]
    assert applied.failures == {}

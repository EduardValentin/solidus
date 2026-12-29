from datetime import date

from solidus.figures.breakdown_candidates import breakdown_candidate
from solidus.figures.breakdowns import AnnualReportSegments
from solidus.figures.segments import segment_figures
from solidus.kernel.records import Breakdown, BreakdownMember, InstanceFact, Period, SegmentFigure

SEGMENTS = "us-gaap:StatementBusinessSegmentsAxis"
REVENUE = "us-gaap:Revenues"
YEARS = range(2017, 2027)


def year_end(year):
    return date(year, 12, 31)


def row(member, value, year=2026, axis=SEGMENTS, label=None, extra=()):
    dimensions = ((axis, member, member.rpartition(":")[2] if label is None else label), *extra)
    return SegmentFigure(REVENUE, "Revenues", dimensions, Period(date(year, 1, 1), year_end(year)), value)


def report(rows, year=2026, total=1000.0):
    return AnnualReportSegments(year, year_end(year), year_end(year - 1), total, frozenset({REVENUE}), rows)


def split(year=2026, north=700.0, south=300.0, total=1000.0):
    return report([row("n:North", north, year), row("n:South", south, year)], year, total)


def names(breakdown):
    return [member.name for member in breakdown.members]


def test_the_members_of_the_axis_in_the_latest_year_become_the_members():
    older = report([row("n:East", 1000.0, 2025)], 2025)

    assert breakdown_candidate("segments", [older, split()], YEARS) == Breakdown(
        "segments", "revenue",
        (BreakdownMember("North", ("n:North",)), BreakdownMember("South", ("n:South",))), 2026, None)


def test_an_axis_is_matched_with_either_prefix():
    rows = [row("n:A", 600.0, axis="us-gaap:StatementGeographicalAxis"),
            row("n:B", 400.0, axis="srt:StatementGeographicalAxis"),
            row("n:Widgets", 1000.0, axis="srt:ProductOrServiceAxis")]

    assert names(breakdown_candidate("regions", [report(rows)], YEARS)) == ["A", "B"]


def test_rows_with_two_dimensions_are_left_out():
    part = row("n:NorthOnline", 200.0, extra=(("srt:SubsegmentsAxis", "n:Online", "Online"),))
    latest = report([*split().figures, part])

    assert names(breakdown_candidate("segments", [latest], YEARS)) == ["North", "South"]


def test_members_are_ordered_by_their_latest_value():
    latest = report([row("n:Small", 100.0), row("n:TieB", 200.0), row("n:Big", 500.0), row("n:TieA", 200.0)])

    assert names(breakdown_candidate("segments", [latest], YEARS)) == ["Big", "TieA", "TieB", "Small"]


def test_members_that_do_not_add_up_give_none():
    assert breakdown_candidate("segments", [split(total=2000.0)], YEARS) is None


def test_one_member_gives_none():
    assert breakdown_candidate("segments", [report([row("n:All", 1000.0)])], YEARS) is None


def test_two_members_with_one_label_give_none():
    rows = [row("n:A", 600.0, label="Brand"), row("n:B", 400.0, label="Brand")]

    assert breakdown_candidate("segments", [report(rows)], YEARS) is None


def test_a_member_with_no_label_gives_none():
    rows = [row("n:A", 600.0, label=""), row("n:B", 400.0)]

    assert breakdown_candidate("segments", [report(rows)], YEARS) is None


def test_a_name_with_no_rows_on_its_axis_gives_none():
    assert breakdown_candidate("channels", [split()], YEARS) is None


def test_no_reports_give_none():
    assert breakdown_candidate("segments", [], YEARS) is None


def years(breakdown):
    return breakdown.fiscal_year_from, breakdown.fiscal_year_to


def test_the_range_starts_where_the_unbroken_run_starts():
    reports = [split(2023, total=2000.0), split(2024), split(2025), split(2026)]

    assert years(breakdown_candidate("segments", reports, YEARS)) == (2024, None)


def test_a_gap_in_the_years_ends_the_run():
    assert years(breakdown_candidate("segments", [split(2023), split(2025), split(2026)], YEARS)) == (2025, None)


def test_a_single_year_is_accepted():
    assert years(breakdown_candidate("segments", [split(2025, total=2000.0), split(2026)], YEARS)) == (2026, None)


def test_the_sum_may_differ_by_the_tolerance_and_no_more():
    assert breakdown_candidate("segments", [split(total=1001.0)], YEARS) is not None
    assert breakdown_candidate("segments", [split(total=1001.1)], YEARS) is None


def test_the_years_step_over_a_name_the_company_never_used():
    reports = [split(year) for year in (2021, 2023, 2024, 2025, 2026)]

    assert breakdown_candidate("segments", reports, [2021, 2023, 2024, 2025, 2026]).fiscal_year_from == 2021
    assert breakdown_candidate("segments", reports, range(2021, 2027)).fiscal_year_from == 2023


def test_one_fixed_dimension_can_qualify_the_whole_breakdown():
    fixed = (("srt:ProductOrServiceAxis", "ex:Service", "Service"),)
    latest = report([row("n:A", 600, extra=fixed), row("n:B", 400, extra=fixed), row("n:Subset", 350)])

    chosen = breakdown_candidate("segments", [latest], YEARS)

    assert chosen.members == (BreakdownMember("A", ("ex:Service", "n:A")),
                              BreakdownMember("B", ("ex:Service", "n:B")))


def test_multiple_reconciling_slices_are_ambiguous():
    rows = [row(tag, amount, extra=(("srt:ProductOrServiceAxis", product, "Product"),))
            for product in ("ex:First", "ex:Second") for tag, amount in (("n:A", 600), ("n:B", 400))]

    assert breakdown_candidate("segments", [report(rows)], YEARS) is None


def test_a_previous_selection_of_standard_members_must_reconcile_on_the_new_company():
    axis = "srt:StatementGeographicalAxis"
    members = (BreakdownMember("Old A", ("country:A",)), BreakdownMember("Old B", ("country:B",)))
    examples = frozenset({Breakdown("regions", "revenue", members, 2020, 2021)})
    rows = [row("country:A", 650, axis=axis), row("country:B", 350, axis=axis), row("ex:Abroad", 350, axis=axis)]

    chosen = breakdown_candidate("regions", [report(rows)], YEARS, examples)

    assert names(chosen) == ["A", "B"]
    assert chosen.fiscal_year_from == 2026
    assert breakdown_candidate("regions", [report(rows, total=1100)], YEARS, examples) is None


def test_conflicting_revenue_members_are_rejected_in_either_order():
    period = Period(date(2026, 1, 1), year_end(2026))
    facts = [InstanceFact(REVENUE, "USD", period, value, ((SEGMENTS, tag),))
             for tag, value in [("n:A", 700), ("n:A", 500), ("n:B", 300)]]

    for ordered in (facts, facts[::-1]):
        figures = segment_figures(ordered, {})
        assert breakdown_candidate("segments", [report(figures)], YEARS) is None

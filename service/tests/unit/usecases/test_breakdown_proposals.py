from contextlib import closing
from pathlib import Path

import pytest

from database_states import a_writer_holding_the_lock
from research_data.domain.records import CheckResult
from research_data.usecases.errors import DatabaseBusy
from research_data.usecases.breakdowns import BreakdownResult, propose_breakdown
from research_data.usecases.collect_company import collect_company
from research_data.usecases.read import read_data

INSTANCE = Path("0000000000-26-000001") / "mini-20251231_htm.xml"
NORTH = {"name": "North", "tags": ["mini:NorthMember"]}
SOUTH = {"name": "South", "tags": ["mini:SouthMember"]}
NORTH_SOUTH = [NORTH, SOUTH]
NORTH_SOUTH_LABELS = {"North": "North", "South": "South"}


def propose(context, members=NORTH_SOUTH, name="segments", **years):
    return propose_breakdown(context, subject="MINI", ticker="MINI", name=name, members=members, **years)


def rows(context, table, **filters):
    return read_data(context, subject="MINI", table=table, ticker="MINI", filters=filters)


def stored_breakdowns(context):
    with closing(context.read_store("MINI")) as store:
        return store.breakdowns("MINI")


def figures(context):
    with closing(context.read_store("MINI")) as store:
        return [(each.fiscal_year, each.member, each.value, each.share_pct, each.growth_pct)
                for each in store.breakdown_figures("MINI")]


def breakdown_checks(context):
    return [(row["fiscal_year"], row["status"], row["detail"])
            for row in rows(context, "checks") if row["name"] == "breakdown:segments"]


def edit_instance(mini_sec, edit):
    path = mini_sec / INSTANCE
    path.write_text(edit(path.read_text()))


def _with_an_earlier_year(text):
    def earlier(line):
        return (line.replace("d-2025-", "d-2024-").replace("2025-", "2024-")
                .replace(">700<", ">350<").replace(">300<", ">150<"))

    lines = text.splitlines(keepends=True)
    return "".join(
        line + (earlier(line) if "d-2025-north" in line or "d-2025-south" in line else "") for line in lines)


def _collected_with_two_segment_years(context, mini_sec):
    edit_instance(mini_sec, _with_an_earlier_year)
    collect_company(context, subject="MINI", ticker="MINI")
    return context


@pytest.fixture
def collected_mini_with_two_segment_years(context_mini, mini_sec):
    return _collected_with_two_segment_years(context_mini, mini_sec)


@pytest.fixture
def sqlite_collected_mini_with_two_segment_years(sqlite_context_mini, mini_sec):
    return _collected_with_two_segment_years(sqlite_context_mini, mini_sec)


def test_an_accepted_breakdown_is_stored_with_its_figures(sqlite_collected_mini_with_two_segment_years):
    context = sqlite_collected_mini_with_two_segment_years
    result = propose(context)
    assert result == BreakdownResult(
        True, [], {2024: {"North": 350.0, "South": 150.0}, 2025: {"North": 700.0, "South": 300.0}},
        NORTH_SOUTH_LABELS)
    assert figures(context) == [
        (2024, "North", 350.0, 70.0, None), (2024, "South", 150.0, 30.0, None),
        (2025, "North", 700.0, 70.0, 100.0), (2025, "South", 300.0, 30.0, 100.0)]
    [stored] = rows(context, "breakdowns")
    assert (stored["name"], stored["line_item"], stored["fiscal_year_from"], stored["fiscal_year_to"]) == (
        "segments", "revenue", None, None)
    assert breakdown_checks(context) == [(2024, "pass", ""), (2025, "pass", "")]


def test_the_result_lists_years_and_members_as_text_keys():
    result = BreakdownResult(True, [], {2025: {"North": 700.0}}, {"North": "North"})
    assert result.to_dict() == {"accepted": True, "reasons": [], "values": {"2025": {"North": 700.0}},
                                "labels": {"North": "North"}}


def test_a_year_whose_annual_report_has_no_segment_figures_is_refused(collected_mini):
    result = propose(collected_mini)
    assert result == BreakdownResult(False, ["no member of segments has a value in 2024"], {}, NORTH_SOUTH_LABELS)
    assert propose(collected_mini, fiscal_year_from=2025).accepted


def test_a_breakdown_that_does_not_add_up_is_refused_and_stores_nothing(sqlite_collected_mini):
    result = propose(sqlite_collected_mini, members=[NORTH], fiscal_year_from=2025)
    assert result == BreakdownResult(
        False, ["members add up to 0 against revenue of 0 in 2025 (millions)"], {}, {"North": "North"})
    assert stored_breakdowns(sqlite_collected_mini) == []
    assert figures(sqlite_collected_mini) == []
    assert breakdown_checks(sqlite_collected_mini) == []


def test_an_unknown_member_tag_is_refused(collected_mini):
    west = {"name": "West", "tags": ["mini:WestMember"]}
    result = propose(collected_mini, members=[*NORTH_SOUTH, west], fiscal_year_from=2025)
    assert result == BreakdownResult(False, ["West has no figure in 2025"], {}, NORTH_SOUTH_LABELS)
    assert stored_breakdowns(collected_mini) == []


def test_a_malformed_proposal_is_refused_with_every_reason(collected_mini):
    members = [NORTH, {"name": "North", "tags": ["mini:SouthMember"]}, {"name": "", "tags": ["mini:EastMember"]},
               {"name": "West", "tags": []}, {"name": "Again", "tags": ["mini:NorthMember"]}]
    result = propose(collected_mini, members=members, name="divisions")
    assert result == BreakdownResult(False, [
        "divisions is not a breakdown; use one of segments, regions, products, channels",
        "member 3 has no name",
        "West has no tags",
        "two members are named North",
        "North and Again have the same tags",
    ], {}, {})
    assert stored_breakdowns(collected_mini) == []


@pytest.mark.parametrize("members, reasons", [
    ("North", ["members must be a list of objects, each with a name and a list of tags"]),
    ({"name": "North", "tags": ["mini:NorthMember"]},
     ["members must be a list of objects, each with a name and a list of tags"]),
    (["North", SOUTH], ["member 1 must be an object with a name and a list of tags"]),
    ([{"name": "North", "tags": "mini:NorthMember"}, SOUTH],
     ["North's tags must be a list of text, not one piece of text"]),
    ([{"name": "North", "tags": {"axis": "mini:NorthMember"}}, SOUTH], ["North's tags must be a list of text"]),
    ([{"name": "North", "tags": ["mini:NorthMember", 7]}, SOUTH], ["North's tags must be a list of text"]),
    ([{"name": ["North"], "tags": ["mini:NorthMember"]}, SOUTH], ["member 1's name must be text"]),
])
def test_a_member_of_the_wrong_shape_is_refused_with_a_sentence(collected_mini, members, reasons):
    assert propose(collected_mini, members=members, fiscal_year_from=2025) == BreakdownResult(
        False, reasons, {}, {})
    assert stored_breakdowns(collected_mini) == []


def test_a_breakdown_with_no_members_is_refused(collected_mini):
    assert propose(collected_mini, members=[]) == BreakdownResult(
        False, ["a breakdown needs at least one member"], {}, {})


def test_a_year_range_outside_the_collected_years_is_refused(collected_mini):
    assert propose(collected_mini, fiscal_year_from=2030) == BreakdownResult(
        False, ["the year range covers no collected fiscal year"], {}, {})


def test_a_second_proposal_replaces_the_years_it_covers(sqlite_collected_mini_with_two_segment_years):
    context = sqlite_collected_mini_with_two_segment_years
    assert propose(context).accepted
    renamed = [{"name": "Northern", "tags": NORTH["tags"]}, {"name": "Southern", "tags": SOUTH["tags"]}]
    assert propose(context, members=renamed, fiscal_year_from=2025).accepted
    assert [(row["fiscal_year_from"], row["fiscal_year_to"]) for row in rows(context, "breakdowns")] == [
        (None, 2024), (2025, None)]
    assert [(year, member) for year, member, *_ in figures(context)] == [
        (2024, "North"), (2024, "South"), (2025, "Northern"), (2025, "Southern")]
    assert breakdown_checks(context) == [(2024, "pass", ""), (2025, "pass", "")]


def test_a_stored_breakdown_is_applied_again_on_the_next_collection(collected_mini):
    assert propose(collected_mini, fiscal_year_from=2025).accepted
    collected_mini.store("MINI").replace_breakdown_figures("MINI", [])
    receipt = collect_company(collected_mini, subject="MINI", ticker="MINI")
    assert figures(collected_mini) == [(2025, "North", 700.0, 70.0, None), (2025, "South", 300.0, 30.0, None)]
    assert CheckResult("breakdown:segments", 2025, "pass", "") in receipt.checks


def test_a_breakdown_that_stops_adding_up_keeps_earlier_years_and_fails_a_check(
        sqlite_collected_mini_with_two_segment_years, mini_sec):
    context = sqlite_collected_mini_with_two_segment_years
    assert propose(context).accepted
    edit_instance(mini_sec, lambda text: text.replace(
        'contextRef="d-2025-north" unitRef="usd" decimals="0">700<',
        'contextRef="d-2025-north" unitRef="usd" decimals="0">650<'))
    receipt = collect_company(context, subject="MINI", ticker="MINI")
    assert [(year, member) for year, member, *_ in figures(context)] == [(2024, "North"), (2024, "South")]
    assert breakdown_checks(context) == [
        (2024, "pass", ""), (2025, "fail", "members add up to 0 against revenue of 0 in 2025 (millions)")]
    assert receipt.status == "complete_with_gaps"
    assert CheckResult("breakdown:segments", 2025, "fail", "the members no longer add up to revenue") in receipt.checks


def test_a_busy_database_refuses_the_proposal(sqlite_collected_mini, short_lock_timeout):
    with a_writer_holding_the_lock(sqlite_collected_mini.database_path("MINI")):
        result = propose(sqlite_collected_mini, fiscal_year_from=2025)
    assert result == BreakdownResult(False, [str(DatabaseBusy())], {}, {})
    assert stored_breakdowns(sqlite_collected_mini) == []

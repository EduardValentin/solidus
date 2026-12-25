from contextlib import closing
from pathlib import Path

from solidus.collection.usecases.chosen_breakdowns import candidate_breakdowns
from solidus.collection.usecases.derivation import derive_company, save_breakdown, with_breakdowns
from solidus.kernel.records import Breakdown, BreakdownMember

INSTANCE = Path("0000000000-26-000001") / "mini-20251231_htm.xml"
MEMBERS = (BreakdownMember("North", ("mini:NorthMember",)), BreakdownMember("South", ("mini:SouthMember",)))
SEGMENTS = Breakdown("segments", "revenue", MEMBERS, 2025, None)


def also_filed_by_region(mini_sec):
    path = mini_sec / INSTANCE
    lines = path.read_text().splitlines(keepends=True)
    path.write_text("".join(
        line + (line.replace("d-2025-", "d-2025-region-").replace(
            "us-gaap:StatementBusinessSegmentsAxis", "srt:StatementGeographicalAxis") if "d-2025-" in line else "")
        for line in lines))


def test_a_name_with_a_saved_breakdown_gets_no_candidate(context_mini, mini_sec):
    also_filed_by_region(mini_sec)
    derived = derive_company(context_mini, ticker="MINI")
    with closing(context_mini.store()) as store:
        store.upsert_company(derived.company, context_mini.now())
        save_breakdown(store, "MINI", Breakdown("segments", "revenue", MEMBERS[:1], None, 2020))

    assert [each.name for each in candidate_breakdowns(derive_company(context_mini, ticker="MINI"))] == ["regions"]


def test_each_free_name_is_tried_on_its_own_axis(context_mini, mini_sec):
    also_filed_by_region(mini_sec)

    assert candidate_breakdowns(derive_company(context_mini, ticker="MINI")) == [
        SEGMENTS, Breakdown("regions", "revenue", MEMBERS, 2025, None)]


def test_a_derivation_takes_breakdowns_without_asking_the_sec_again(context_mini):
    derived = derive_company(context_mini, ticker="MINI")
    context_mini.sec.fail_on = {"company_facts.json"}

    chosen = with_breakdowns(derived, [SEGMENTS])

    assert [(each.fiscal_year, each.member, each.value) for each in chosen.breakdown_figures] == [
        (2025, "North", 700.0), (2025, "South", 300.0)]
    assert (chosen.fetched, chosen.saved) == (derived.fetched, derived.saved)

from contextlib import closing

import pytest

from solidus.collection.usecases.chosen_breakdowns import candidate_breakdowns
from solidus.collection.usecases.derivation import derive_company, save_breakdown, with_breakdowns
from solidus.kernel.records import Breakdown, BreakdownMember
from support.mini_company import also_filed_by_region

MEMBERS = (BreakdownMember("North", ("mini:NorthMember",)), BreakdownMember("South", ("mini:SouthMember",)))
SEGMENTS = Breakdown("segments", "revenue", MEMBERS, 2025, None)


@pytest.mark.parametrize("prior", [
    Breakdown("segments", "revenue", MEMBERS, None, 2024),
    Breakdown("segments", "revenue", MEMBERS[:1], None, None),
])
def test_an_expired_or_single_member_selection_does_not_block_a_new_split(context_mini, mini_sec, prior):
    also_filed_by_region(mini_sec)
    derived = derive_company(context_mini, ticker="MINI")
    with closing(context_mini.store()) as store:
        store.upsert_company(derived.company, context_mini.now())
        save_breakdown(store, "MINI", prior)

    assert [each.name for each in candidate_breakdowns(derive_company(context_mini, ticker="MINI"))] == ["segments", "regions"]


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

from contextlib import closing

import pytest

from research_data.domain.records import LineItemMapping
from research_data.usecases.derivation import WriteRefused, derive_company, save_mapping, write_derived

BILLS = LineItemMapping("short_term_investments", "mini:TreasuryBillsCurrent", None, None, "agent")


def stored_investments(context):
    with closing(context.read_store()) as store:
        return {value.fiscal_year: value.value for value in store.line_item_values("MINI")
                if (value.line_item, value.period_type) == ("short_term_investments", "FY")}


def a_mapping_saved_after_the_derivation(context):
    derived = derive_company(context, ticker="MINI")
    with closing(context.store()) as store:
        save_mapping(store, "MINI", BILLS)
    return derived


def test_a_mapping_saved_between_the_derivation_and_the_write_is_in_the_values_stored(collected_mini):
    assert stored_investments(collected_mini) == {2024: None, 2025: None}
    made_before = a_mapping_saved_after_the_derivation(collected_mini)
    stored = write_derived(collected_mini, made_before)
    assert stored_investments(collected_mini) == {2024: 100.0, 2025: 200.0}
    assert stored is not made_before and list(stored.saved.mappings) == [BILLS]


def test_a_derivation_made_with_the_saved_corrections_is_stored_as_it_is(collected_mini):
    derived = derive_company(collected_mini, ticker="MINI")
    assert write_derived(collected_mini, derived, refusal=lambda fresh: ["never asked"]) is derived


def test_a_check_that_fails_on_the_new_derivation_stores_nothing(collected_mini):
    made_before = a_mapping_saved_after_the_derivation(collected_mini)
    with pytest.raises(WriteRefused) as refused:
        write_derived(collected_mini, made_before, refusal=lambda fresh: ["it no longer holds"])
    assert refused.value.reasons == ["it no longer holds"]
    assert list(refused.value.derived.saved.mappings) == [BILLS]
    assert stored_investments(collected_mini) == {2024: None, 2025: None}

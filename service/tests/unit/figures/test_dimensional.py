from dataclasses import replace
from datetime import date

import pytest

from solidus.figures.dimensional import member_sums, precise_facts
from solidus.figures.segments import segment_figures
from solidus.kernel.records import CalculationArc, InstanceFact, Period

END = date(2025, 12, 31)
YEAR = Period(date(2025, 1, 1), END)
PAID = "us-gaap:PaymentsToAcquireBusinessesNetOfCashAcquired"
INVESTING = "us-gaap:NetCashProvidedByUsedInInvestingActivities"
AXIS = "us-gaap:BusinessAcquisitionAxis"
ARCS = [CalculationArc("cash", INVESTING, PAID, -1), CalculationArc("cash", INVESTING, "ex:Sales", 1)]
FIRST = InstanceFact(PAID, "USD", YEAR, 123, ((AXIS, "ex:First"),), 0)
SECOND = InstanceFact(PAID, "USD", YEAR, 8, ((AXIS, "ex:Second"),), 0)
TOTAL = InstanceFact(INVESTING, "USD", YEAR, -100, ())
SALES = InstanceFact("ex:Sales", "USD", YEAR, 31, ())


def test_a_repeated_rounded_member_is_counted_once_at_the_precision_matching_the_investing_total():
    rounded = replace(FIRST, value=120, decimals=-1)
    facts = [rounded, FIRST, SECOND, TOTAL, SALES]

    subtotal = member_sums(facts, ARCS)[PAID, END]

    assert subtotal.value == 131
    assert subtotal.members == ("ex:First", "ex:Second")
    assert sorted(row.value for row in segment_figures(facts, {})) == [8, 123]


@pytest.mark.parametrize("facts", [
    [FIRST, SECOND, SALES],
    [FIRST, SECOND, TOTAL],
    [FIRST, SECOND, TOTAL, SALES, replace(FIRST, value=124)],
    [FIRST, SECOND, TOTAL, SALES, replace(FIRST, dimensions=())],
    [FIRST, replace(SECOND, unit="shares"), TOTAL, SALES],
    [FIRST, replace(SECOND, dimensions=(("ex:DifferentAxis", "ex:Second"),)), TOTAL, SALES],
    [FIRST, replace(SECOND, period=Period(date(2025, 10, 1), END)), TOTAL, SALES],
    [FIRST, SECOND, replace(TOTAL, value=-101), SALES],
])
def test_unproven_member_totals_are_not_used(facts):
    assert not member_sums(facts, ARCS)


def test_an_instant_breakdown_can_only_supply_the_missing_component_if_assets_reconcile():
    concept = "us-gaap:IntangibleAssetsNetExcludingGoodwill"
    axis = "us-gaap:FiniteLivedIntangibleAssetsByMajorClassAxis"
    instant = Period(None, END)
    facts = [InstanceFact(concept, "USD", instant, amount, ((axis, member),))
             for member, amount in (("x:Customer", 40), ("x:Brand", 60))]
    facts.append(InstanceFact("us-gaap:Assets", "USD", instant, 100, ()))
    arcs = [CalculationArc("balance", "us-gaap:Assets", concept, 1)]

    assert member_sums(facts, arcs)[concept, END].value == 100
    assert len(segment_figures(facts, {})) == 2


def test_consistent_rounding_at_half_a_unit_retains_the_more_precise_fact_in_either_order():
    precise = replace(FIRST, value=125)
    rounded = replace(FIRST, value=120, decimals=-1)

    assert precise_facts([precise, rounded]) == precise_facts([rounded, precise]) == [precise]
    assert len(precise_facts([precise, replace(rounded, value=110)])) == 2

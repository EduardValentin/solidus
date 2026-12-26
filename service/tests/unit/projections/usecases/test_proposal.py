from dataclasses import replace

import pytest

from port_contracts.projection_store import ALFA, node, nodes_of, projection, save
from fakes import InMemoryProjectionStore
from solidus.kernel.facade import FigureAddress
from solidus.projections.usecases.facade import proposal_problems

DRIVERS = (
    node("stores", reported=FigureAddress(ALFA, "kpi", "stores", "FY")),
    node("sales_per_store"),
    node("revenue", formula="stores * sales_per_store"),
)


def proposal(*, drivers=DRIVERS, cases=("bull", "base", "bear")):
    nodes = (*drivers, *(each for each in nodes_of() if each.name != "revenue"))
    saved = projection(nodes=nodes, cases=cases, stores=10.0, sales_per_store=100.0)
    assumptions = [each.name for each in nodes if each.formula is None]
    return replace(saved, lens="value", rationale="Sales grow.", basis={name: "Stores open." for name in assumptions})


def problems_of(saved):
    store = InMemoryProjectionStore()
    save(store, saved)
    return proposal_problems(store, ALFA)


def test_a_complete_proposal_has_no_problem():
    assert problems_of(proposal()) == []


def test_nothing_stored_is_a_problem():
    assert proposal_problems(InMemoryProjectionStore(), ALFA) == ["no projection is stored"]


def test_a_case_without_values_is_named():
    assert problems_of(proposal(cases=("base",))) == [
        "the bull case has no values", "the bear case has no values"]


@pytest.mark.parametrize(("part", "problem"), [
    ("lens", "the projection has no lens"), ("rationale", "the projection has no rationale")])
def test_a_missing_part_of_the_reasoning_is_a_problem(part, problem):
    assert problems_of(replace(proposal(), **{part: None})) == [problem]


def test_each_assumption_without_a_basis_is_named():
    saved = proposal()
    basis = {name: text for name, text in saved.basis.items() if name not in ("stores", "gross_margin")}

    assert problems_of(replace(saved, basis=basis)) == ["stores has no basis", "gross_margin has no basis"]


def test_a_typed_in_revenue_is_a_problem():
    typed = (node("revenue", reported=FigureAddress(ALFA, "line_item", "revenue", "FY")),)
    saved = projection(nodes=(*typed, *(each for each in nodes_of() if each.name != "revenue")),
                       cases=("bull", "base", "bear"))
    basis = {each.name: "Stores open." for each in saved.tree.nodes if each.formula is None}
    saved = replace(saved, lens="value", rationale="Sales grow.", basis=basis)

    assert problems_of(saved) == ["revenue is typed in; compute it from the figures that drive it"]


def test_a_tree_with_no_tracked_assumption_is_a_problem():
    untracked = (node("stores"), *DRIVERS[1:])

    assert problems_of(proposal(drivers=untracked)) == [
        "no assumption is tracked against a reported figure; link at least one with reported"]

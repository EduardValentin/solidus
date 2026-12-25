import dataclasses

import pytest

from solidus.kernel.facade import (
    CASE_FIGURES,
    DERIVED_FIGURES,
    NODE_UNITS,
    ProjectionNode,
    ProjectionRefused,
    REQUIRED_NODES,
    RESERVED_NAMES,
)


def test_a_node_is_an_assumption_unless_it_has_a_formula():
    assumption = ProjectionNode("restaurants", "Restaurants", "count")
    computed = dataclasses.replace(assumption, formula="prior(restaurants) + openings")

    assert assumption.formula is None
    assert (assumption.reported, assumption.better, assumption.base_value) == (None, "higher", None)
    assert computed.formula == "prior(restaurants) + openings"


def test_a_refusal_keeps_every_reason_and_reads_as_one_sentence_list():
    refusal = ProjectionRefused(["the price must be above zero", "margin is not a node of the tree"])

    assert refusal.reasons == ("the price must be above zero", "margin is not a node of the tree")
    assert str(refusal) == "the price must be above zero; margin is not a node of the tree"
    with pytest.raises(ValueError):
        raise refusal


def test_the_reserved_names_cover_every_figure_the_service_computes():
    assert set(RESERVED_NAMES) == {*DERIVED_FIGURES, *CASE_FIGURES, "prior"}
    assert not set(RESERVED_NAMES) & set(REQUIRED_NODES)
    assert {*DERIVED_FIGURES.values(), *CASE_FIGURES.values()} <= set(NODE_UNITS)

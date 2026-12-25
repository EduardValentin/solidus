import pytest

from solidus.figures.facade import project_tree, tree_problems
from solidus.kernel.facade import (
    CaseValues,
    FigureAddress,
    ProjectionNode,
    ProjectionRefused,
    ProjectionTree,
    REQUIRED_NODES,
)


def _node(name, formula=None, **fields):
    return ProjectionNode(**{"name": name, "label": name, "unit": "USD", "formula": formula, **fields})


REQUIRED = tuple(_node(name) for name in REQUIRED_NODES)


def _tree(*nodes):
    replaced = {node.name for node in nodes}
    return ProjectionTree("NKE", 2026, (*nodes, *(node for node in REQUIRED if node.name not in replaced)))


def _case(tree, **changed):
    values = {node.name: (1.0,) * 5 for node in tree.nodes if node.formula is None}
    return CaseValues("base", {**values, **changed})


def _refusal(tree, case, base=()):
    with pytest.raises(ProjectionRefused) as refused:
        project_tree(tree, case, dict(base), 50.0)
    return list(refused.value.reasons)


def _circle(path):
    return f"these nodes depend on each other in a circle: {path}; make one of them an assumption"


def test_a_sound_tree_has_no_problems():
    tree = _tree(
        _node("restaurants", unit="count", reported=FigureAddress("NKE", "text_figure", "restaurants", "FY")),
        _node("sales_per_restaurant", better="lower"),
        _node("revenue", "restaurants * sales_per_restaurant"),
    )

    assert tree_problems(tree) == []


def test_a_cycle_is_refused_and_named():
    tree = _tree(_node("a", "b + 1"), _node("b", "c * 2"), _node("c", "a"))

    assert tree_problems(tree) == [_circle("a → b → c → a")]


def test_a_node_that_names_itself_is_a_circle_of_one():
    assert tree_problems(_tree(_node("a", "a + 1"))) == [_circle("a → a")]


def test_circles_that_share_no_node_are_each_named():
    tree = _tree(_node("a", "b"), _node("b", "a"), _node("c", "d"), _node("d", "c"))

    assert tree_problems(tree) == [_circle("a → b → a"), _circle("c → d → c")]


def test_circles_that_share_a_node_are_each_named():
    tree = _tree(_node("a", "b"), _node("b", "a + c"), _node("c", "b"))

    assert tree_problems(tree) == [_circle("a → b → a"), _circle("b → c → b")]


def test_circles_that_share_a_dependency_are_each_named():
    tree = _tree(_node("a", "b + c"), _node("b", "d"), _node("c", "d"), _node("d", "a"))

    assert tree_problems(tree) == [_circle("a → b → d → a"), _circle("a → c → d → a")]


def test_a_node_that_only_leads_into_a_circle_is_not_part_of_it():
    tree = _tree(_node("revenue", "a"), _node("a", "b"), _node("b", "a"))

    assert tree_problems(tree) == [_circle("a → b → a")]


def test_reading_the_year_before_makes_no_circle():
    tree = _tree(_node("a", "prior(a) + prior(b)"), _node("b", "-(a * 2)"))

    assert tree_problems(tree) == []


def test_a_missing_required_figure_is_refused():
    tree = ProjectionTree("NKE", 2026, tuple(node for node in REQUIRED if node.name != "net_income"))

    assert tree_problems(tree) == [
        "the tree has no node named net_income; add it as an assumption or with a formula",
    ]


@pytest.mark.parametrize("formula", ["restaurants * 2", "prior(restaurants)", "restaurants + prior(restaurants)"])
def test_a_formula_over_an_unknown_name_is_refused(formula):
    assert tree_problems(_tree(_node("revenue", formula))) == [
        "the formula of revenue names restaurants, which is not a node of the tree",
    ]


def test_a_formula_that_does_not_parse_is_refused_with_its_position():
    assert tree_problems(_tree(_node("revenue", "net_income $ 2"), _node("gross_profit", ""))) == [
        "the formula of revenue does not parse: expected an operator or the end of the formula at position 12",
        'the formula of gross_profit does not parse: expected a number, a name, "-" or "(" at position 1',
    ]


def test_a_reserved_or_repeated_name_is_refused():
    tree = _tree(_node("eps"), _node("prior"), _node("a"), _node("a"), _node("a"))

    assert tree_problems(tree) == [
        "a appears more than once; give each node its own name",
        "eps is a name the service computes; choose another name",
        "prior is a name the service computes; choose another name",
    ]


def test_a_circle_through_either_node_of_a_repeated_name_is_named():
    tree = _tree(_node("a", "b"), _node("a", "c"), _node("b"), _node("c", "a"))

    assert tree_problems(tree) == [
        "a appears more than once; give each node its own name",
        _circle("a → c → a"),
    ]


@pytest.mark.parametrize("name", ["Revenue", "2nd_store", "_a", "store-count", "a\n", "", "é"])
def test_a_name_a_formula_could_not_read_is_refused(name):
    assert tree_problems(_tree(_node(name))) == [
        f"{name} is not a node name; use lower-case letters, digits and underscores, starting with a letter",
    ]


def test_an_unknown_unit_is_refused():
    assert tree_problems(_tree(_node("a", unit="EUR"))) == [
        "a has the unit EUR; use one of USD, USD per share, percent, ratio, shares, days, count",
    ]


def test_an_unknown_better_is_refused():
    assert tree_problems(_tree(_node("a", better="more"))) == ["a says better is more; use higher or lower"]


def test_a_figure_of_another_company_is_refused():
    address = FigureAddress("LULU", "line_item", "revenue", "FY")

    assert tree_problems(_tree(_node("revenue", reported=address))) == [
        "revenue is tracked against a figure of LULU; a node may name only a figure of NKE",
    ]


def test_a_projection_figure_is_refused_as_the_reported_figure():
    address = FigureAddress("NKE", "projection", "revenue", "FY")

    assert tree_problems(_tree(_node("revenue", reported=address))) == [
        "revenue is tracked against a projection figure; name a reported figure",
    ]


def test_every_problem_of_a_tree_is_listed_at_once():
    broken = _node("Bad", "missing + a", unit="EUR", better="more",
                   reported=FigureAddress("LULU", "projection", "revenue", "FY"))
    nodes = (broken, broken, _node("eps", "1 +"), _node("a", "b"), _node("b", "a"))
    tree = ProjectionTree("NKE", 2026, (*nodes, *REQUIRED[1:]))

    assert tree_problems(tree) == [
        "the tree has no node named revenue; add it as an assumption or with a formula",
        "Bad appears more than once; give each node its own name",
        "Bad is not a node name; use lower-case letters, digits and underscores, starting with a letter",
        "the formula of Bad names missing, which is not a node of the tree",
        "Bad is tracked against a figure of LULU; a node may name only a figure of NKE",
        "Bad is tracked against a projection figure; name a reported figure",
        "Bad has the unit EUR; use one of USD, USD per share, percent, ratio, shares, days, count",
        "Bad says better is more; use higher or lower",
        "eps is a name the service computes; choose another name",
        'the formula of eps does not parse: expected a number, a name, "-" or "(" at position 4',
        _circle("a → b → a"),
    ]


def test_a_broken_tree_is_refused_before_its_values_are_read():
    tree = _tree(_node("revenue", "restaurants"))

    assert _refusal(tree, CaseValues("best", {})) == [
        "the formula of revenue names restaurants, which is not a node of the tree",
    ]


def test_missing_values_are_refused_and_named():
    tree = _tree(_node("restaurants"), _node("revenue", "restaurants"))
    values = {name: given for name, given in _case(tree).values.items() if name not in ("restaurants", "net_income")}

    assert _refusal(tree, CaseValues("bull", values)) == [
        "restaurants has no values in the bull case; give its five values",
        "net_income has no values in the bull case; give its five values",
    ]


def test_a_value_for_a_computed_node_is_refused():
    tree = _tree(_node("revenue", "net_income * 10"))

    assert _refusal(tree, _case(tree, revenue=(1.0,) * 5)) == [
        "revenue is computed by a formula; set the assumptions it depends on instead",
    ]


@pytest.mark.parametrize("count", [0, 4, 6])
def test_a_case_with_four_values_is_refused(count):
    tree = _tree()

    assert _refusal(tree, _case(tree, revenue=(1.0,) * count)) == [
        f"revenue has {count} values; give exactly five, one for each year from FY2027 to FY2031",
    ]


@pytest.mark.parametrize("value", [None, True, "5", float("nan"), float("inf"), float("-inf"), 10 ** 400])
def test_a_value_that_is_not_a_finite_number_is_refused_with_its_year(value):
    tree = _tree()

    assert _refusal(tree, _case(tree, revenue=(1, 1.0, value, 1.0, 1.0))) == [
        "revenue has a value that is not a number in FY2029",
    ]


def test_every_problem_of_the_values_is_listed_at_once():
    tree = _tree(_node("revenue", "net_income * 10"))
    given = _case(tree, revenue=(1.0,) * 5, net_income=(None, 1.0, 1.0, True), stores=(1.0,) * 5).values
    values = {name: numbers for name, numbers in given.items() if name != "gross_profit"}

    assert _refusal(tree, CaseValues("best", values)) == [
        "best is not a case; use one of bull, base, bear",
        "revenue is computed by a formula; set the assumptions it depends on instead",
        "gross_profit has no values in the best case; give its five values",
        "net_income has 4 values; give exactly five, one for each year from FY2027 to FY2031",
        "net_income has a value that is not a number in FY2027",
        "net_income has a value that is not a number in FY2030",
        "stores is not a node of the tree",
    ]

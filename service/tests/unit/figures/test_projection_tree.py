from datetime import date

import pytest

from solidus.figures.facade import project, project_tree, tree_problems
from solidus.kernel.facade import (
    CaseValues,
    DERIVED_FIGURES,
    FigureAddress,
    ProjectionAssumptions,
    ProjectionBase,
    ProjectionNode,
    ProjectionRefused,
    ProjectionTree,
    ProjectionYear,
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


def _refusal(tree, case, base=(), *, price=50.0):
    with pytest.raises(ProjectionRefused) as refused:
        project_tree(tree, case, dict(base), price)
    return list(refused.value.reasons)


def _figure(projection, name):
    return [year.figures[name] for year in projection.years]


def _no_base(name):
    return (f"prior({name}) needs the base year's value of {name}, and the base holds none; "
            f"link {name} to a reported figure or give it a base value")


def _no_value(name, year):
    return f"{name} has no value in FY{year}: its formula divides by zero or reads a figure with no value"


def _too_large(name, year):
    return f"{name} is too large to show in FY{year}; lower the values that drive it"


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


@pytest.mark.parametrize(("formula", "position"), [
    ("(" * 2000 + "net_income" + ")" * 2000, 101), ("-" * 2000 + "net_income", 101), ("1" + "+1" * 2000, 202),
])
def test_a_formula_too_long_to_calculate_is_refused_with_its_position(formula, position):
    assert tree_problems(_tree(_node("revenue", formula))) == [
        "the formula of revenue does not parse: expected at most 100 operators and opening parentheses, "
        f"and found another at position {position}",
    ]


@pytest.mark.parametrize("formula", ["(" * 100 + "net_income" + ")" * 100, "net_income" + " + 0" * 100])
def test_a_formula_at_the_length_limit_is_calculated(formula):
    tree = _tree(_node("revenue", formula))

    assert _figure(project_tree(tree, _case(tree), {}, 50.0), "revenue") == [1.0] * 5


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


def test_a_missing_base_value_is_listed_with_the_problems_of_the_values():
    tree = _tree(_node("revenue", "prior(revenue) * 2"))

    assert _refusal(tree, _case(tree, stores=(1.0,) * 5)) == [
        "stores is not a node of the tree",
        _no_base("revenue"),
    ]


def test_revenue_from_restaurants_times_sales_per_restaurant():
    tree = _tree(
        _node("revenue", "restaurants * sales_per_restaurant"), _node("restaurants"), _node("sales_per_restaurant"),
    )
    case = _case(tree, restaurants=(100, 110, 120, 130, 140), sales_per_restaurant=(2.0,) * 5)

    projection = project_tree(tree, case, {}, 50.0)

    assert projection.scenario == "base"
    assert [year.fiscal_year for year in projection.years] == [2027, 2028, 2029, 2030, 2031]
    assert _figure(projection, "revenue") == [200.0, 220.0, 240.0, 260.0, 280.0]
    assert _figure(projection, "restaurants") == [100.0, 110.0, 120.0, 130.0, 140.0]


def test_a_node_is_calculated_after_the_nodes_it_reads():
    tree = _tree(
        _node("net_income", "operating_profit - 1"), _node("operating_profit", "revenue / 2"),
        _node("revenue", "restaurants * 10"), _node("restaurants"),
    )

    projection = project_tree(tree, _case(tree, restaurants=(1, 2, 3, 4, 5)), {}, 50.0)

    assert _figure(projection, "net_income") == [4.0, 9.0, 14.0, 19.0, 24.0]


def test_prior_reads_the_base_year_in_the_first_year():
    tree = _tree(_node("revenue", "prior(revenue) * 2"), _node("gross_profit", "prior(net_income)"))
    case = _case(tree, net_income=(1.0, 2.0, 3.0, 4.0, 5.0))

    projection = project_tree(tree, case, {"revenue": 100, "net_income": 7.0}, 50.0)

    assert _figure(projection, "revenue") == [200.0, 400.0, 800.0, 1600.0, 3200.0]
    assert _figure(projection, "gross_profit") == [7.0, 1.0, 2.0, 3.0, 4.0]


def test_prior_over_a_name_missing_from_the_base_is_refused():
    tree = _tree(_node("revenue", "prior(net_income) + prior(revenue)"), _node("gross_profit", "prior(revenue)"))

    assert _refusal(tree, _case(tree), {"net_income": 1.0}) == [_no_base("revenue")]


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), 10 ** 400])
def test_a_base_value_that_is_not_a_finite_number_counts_as_none(value):
    tree = _tree(_node("revenue", "prior(revenue) * 2"))

    assert _refusal(tree, _case(tree), {"revenue": value}) == [_no_base("revenue")]


def test_a_division_by_zero_is_refused_with_its_year():
    tree = _tree(_node("revenue", "net_income / restaurants"), _node("restaurants"))

    assert _refusal(tree, _case(tree, restaurants=(1.0, 1.0, 0.0, 1.0, 0.0))) == [
        _no_value("revenue", 2029),
        _no_value("revenue", 2031),
    ]


def test_a_node_with_no_value_is_named_once_at_its_cause():
    tree = _tree(
        _node("revenue", "net_income / restaurants"), _node("restaurants"),
        _node("gross_profit", "revenue / 2"), _node("operating_profit", "prior(gross_profit) + 1"),
    )

    assert _refusal(tree, _case(tree, restaurants=(1.0, 0.0, 1.0, 1.0, 1.0)), {"gross_profit": 1.0}) == [
        _no_value("revenue", 2028),
    ]


def test_a_missing_base_value_is_listed_with_a_division_by_zero_elsewhere():
    tree = _tree(
        _node("revenue", "prior(revenue) * 2"), _node("gross_profit", "net_income / restaurants"), _node("restaurants"),
    )

    assert _refusal(tree, _case(tree, restaurants=(0.0, 1.0, 1.0, 1.0, 1.0))) == [
        _no_base("revenue"),
        _no_value("gross_profit", 2027),
    ]


def test_margins_growth_and_earnings_per_share_follow_from_the_nodes():
    tree = _tree()
    case = _case(
        tree, revenue=(200.0, 250.0, 250.0, 250.0, 250.0), gross_profit=(100.0,) * 5, operating_profit=(50.0,) * 5,
        net_income=(20.0, 25.0, 25.0, 25.0, 25.0), free_cash_flow=(10.0,) * 5, diluted_shares=(4.0,) * 5,
    )

    projection = project_tree(tree, case, {"revenue": 100.0, "net_income": 40.0}, 50.0)

    first, second = projection.years[:2]
    assert {name: first.figures[name] for name in DERIVED_FIGURES} == {
        "gross_margin_pct": 50.0, "operating_margin_pct": 25.0, "net_margin_pct": 10.0, "fcf_margin_pct": 5.0,
        "revenue_growth_pct": 100.0, "net_income_growth_pct": -50.0, "eps": 5.0,
    }
    assert (second.figures["revenue_growth_pct"], second.figures["net_income_growth_pct"]) == (25.0, 25.0)


def test_a_margin_is_empty_when_revenue_is_zero():
    tree = _tree()

    projection = project_tree(tree, _case(tree, revenue=(1.0, 0.0, 1.0, 1.0, 1.0)), {}, 50.0)

    margins = ("gross_margin_pct", "operating_margin_pct", "net_margin_pct", "fcf_margin_pct")
    assert [_figure(projection, name) for name in margins] == [[100.0, None, 100.0, 100.0, 100.0]] * 4


@pytest.mark.parametrize("base", [{}, {"revenue": 0.0, "net_income": 0.0}])
def test_growth_is_empty_when_the_year_before_is_zero_or_missing(base):
    tree = _tree()

    projection = project_tree(tree, _case(tree, revenue=(1.0, 0.0, 2.0, 3.0, 3.0)), base, 50.0)

    assert _figure(projection, "revenue_growth_pct") == [None, -100.0, None, 50.0, 0.0]
    assert _figure(projection, "net_income_growth_pct") == [None, 0.0, 0.0, 0.0, 0.0]


@pytest.mark.parametrize("last", [-1.0, 0.0])
def test_a_loss_in_the_last_year_leaves_no_price_and_no_return(last):
    tree = _tree()

    projection = project_tree(tree, _case(tree, net_income=(1.0, 1.0, 1.0, 1.0, last)), {}, 50.0)

    assert (projection.share_price, projection.yearly_return_pct) == (None, None)
    assert projection.dividends_per_share_total == 5.0


@pytest.mark.parametrize("dividend, share_price", [(4.0, 300.0), (0.0, 320.0)])
def test_the_return_counts_the_dividends(dividend, share_price):
    tree = _tree()
    case = _case(tree, dividend_per_share=(dividend,) * 5, exit_multiple=(1.0, 1.0, 1.0, 1.0, share_price))

    projection = project_tree(tree, case, {}, 10.0)

    assert projection.dividends_per_share_total == dividend * 5
    assert projection.share_price == share_price
    assert projection.yearly_return_pct == pytest.approx(100.0)


def test_a_share_count_of_zero_is_refused():
    tree = _tree()

    assert _refusal(tree, _case(tree, diluted_shares=(1.0, 0.0, 1.0, 1.0, -1.0))) == [
        "diluted_shares must be above zero in FY2028",
        "diluted_shares must be above zero in FY2031",
    ]


@pytest.mark.parametrize("multiple", [0.0, -1.0, 1000.5])
def test_an_exit_multiple_out_of_range_is_refused(multiple):
    tree = _tree()

    assert _refusal(tree, _case(tree, exit_multiple=(1.0, 1.0, 1.0, 1.0, multiple))) == [
        "exit_multiple must be above 0 and at most 1000 in FY2031",
    ]


def test_only_the_last_exit_multiple_has_a_range():
    tree = _tree()

    projection = project_tree(tree, _case(tree, exit_multiple=(0.0, -5.0, 2000.0, 1.0, 1000.0)), {}, 50.0)

    assert projection.share_price == 1000.0


@pytest.mark.parametrize("dividend", [-0.01, -1000.0, 1000000.5])
def test_a_dividend_out_of_range_is_refused(dividend):
    tree = _tree()

    assert _refusal(tree, _case(tree, dividend_per_share=(0.0, dividend, 1000000.0, 1.0, 1.0))) == [
        "dividend_per_share must be between 0 and 1000000 in FY2028",
    ]


@pytest.mark.parametrize("price", [0.0, -1.0, None, float("nan"), float("inf"), 10 ** 400])
def test_a_price_not_above_zero_is_refused(price):
    tree = _tree()

    assert _refusal(tree, _case(tree), price=price) == ["the price must be above zero"]


@pytest.mark.parametrize("value", [1e15, -1e15, 1e308])
def test_a_figure_too_large_to_show_is_refused(value):
    tree = _tree(_node("stores"))

    assert _refusal(tree, _case(tree, stores=(1.0, value, 1.0, 1.0, 9.99e14))) == [_too_large("stores", 2028)]


def test_a_derived_figure_too_large_to_show_is_refused():
    tree = _tree()

    assert _refusal(tree, _case(tree, revenue=(1.0, 1e-14, 1.0, 1.0, 1.0))) == [
        *[_too_large(name, 2028) for name in
          ("gross_margin_pct", "operating_margin_pct", "net_margin_pct", "fcf_margin_pct")],
        _too_large("revenue_growth_pct", 2029),
    ]


def test_a_share_price_and_a_return_too_large_to_show_are_refused():
    tree = _tree()
    case = _case(tree, net_income=(1e13,) * 5, exit_multiple=(1000.0,) * 5, revenue=(1e13,) * 5)

    assert _refusal(tree, case, price=1e-60) == [
        _too_large("share_price", 2031), _too_large("yearly_return_pct", 2031),
    ]


def test_an_overflow_is_refused_once_at_its_cause():
    huge = " * ".join(["1000000000000"] * 30)
    tree = _tree(
        _node("stores", huge), _node("net_income", "stores / 2"), _node("revenue", "prior(stores) + 1"),
        _node("gross_profit", f"{huge} - {huge}"),
    )

    refusal = _refusal(tree, _case(tree), {"stores": 1.0})

    assert sorted(refusal) == sorted(
        _too_large(name, year) for name in ("stores", "gross_profit") for year in range(2027, 2032)
    )


def test_every_limit_is_listed_at_once_with_the_other_problems():
    tree = _tree(
        _node("revenue", "prior(revenue) * 2"), _node("gross_profit", "net_income / stores"), _node("stores"),
    )
    case = _case(
        tree, stores=(0.0, 1.0, 1.0, 1.0, 1.0), diluted_shares=(0.0, 1.0, 1.0, 1.0, 1.0), exit_multiple=(0.0,) * 5,
        dividend_per_share=(-1.0, 1.0, 1.0, 1.0, 1.0), free_cash_flow=(1e15, 1.0, 1.0, 1.0, 1.0),
    )

    assert _refusal(tree, case, price=0.0) == [
        _no_base("revenue"),
        _no_value("gross_profit", 2027),
        "diluted_shares must be above zero in FY2027",
        "exit_multiple must be above 0 and at most 1000 in FY2031",
        "dividend_per_share must be between 0 and 1000000 in FY2027",
        "the price must be above zero",
        _too_large("free_cash_flow", 2027),
    ]


def test_the_limits_of_the_given_values_are_listed_with_the_problems_of_the_values():
    tree = _tree(_node("gross_profit", "revenue / stores"), _node("stores"))
    case = _case(tree, stores=(0.0,) * 4, diluted_shares=(0.0, None, 1.0, 1.0, 1.0))

    assert _refusal(tree, case, price=0.0) == [
        "stores has 4 values; give exactly five, one for each year from FY2027 to FY2031",
        "diluted_shares has a value that is not a number in FY2028",
        "diluted_shares must be above zero in FY2027",
        "the price must be above zero",
    ]


def test_a_tree_of_direct_assumptions_gives_the_same_return_as_the_ten_assumption_model():
    base_year = ProjectionYear(
        fiscal_year=2026, revenue=1000.0, diluted_shares=100.0, revenue_growth_pct=None, net_margin_pct=None,
        net_income=None, fcf_margin_pct=None, fcf=None, eps=None, dividend_per_share=None,
    )
    old = project(ProjectionBase(base_year, 50.0, date(2026, 12, 1)), ProjectionAssumptions(
        revenue_growth_pct_year1=10.0, revenue_growth_pct_year5=6.0, net_margin_pct_year1=10.0,
        net_margin_pct_year5=12.0, fcf_margin_pct_year1=8.0, fcf_margin_pct_year5=9.0, share_count_change_pct=-1.0,
        dividend_per_share_year1=1.0, dividend_growth_pct=5.0, pe_year5=20.0,
    ))
    tree = _tree()
    net_income = tuple(year.net_income for year in old.years)
    case = CaseValues("base", {
        "revenue": tuple(year.revenue for year in old.years),
        "gross_profit": net_income,
        "operating_profit": net_income,
        "net_income": net_income,
        "free_cash_flow": tuple(year.fcf for year in old.years),
        "diluted_shares": tuple(year.diluted_shares for year in old.years),
        "exit_multiple": (20.0,) * 5,
        "dividend_per_share": tuple(year.dividend_per_share for year in old.years),
    })

    new = project_tree(tree, case, {"revenue": 1000.0}, 50.0)

    assert new.share_price == pytest.approx(old.share_price_year5, rel=0, abs=5e-10)
    assert new.yearly_return_pct == pytest.approx(old.yearly_return_pct, rel=0, abs=5e-10)
    assert new.share_price == pytest.approx(37.065328222631, rel=0, abs=5e-10)
    assert new.yearly_return_pct == pytest.approx(-3.156721407623, rel=0, abs=5e-10)

import dataclasses

import pytest

from solidus.figures.formulas import evaluate, FormulaError, names, parse


def _value_of(text, values, prior=None):
    return evaluate(parse(text), values, prior or {})


def test_a_product_of_two_names():
    assert _value_of("restaurants * sales_per_restaurant", {"restaurants": 3, "sales_per_restaurant": 2.5}) == 7.5


def test_prior_reads_the_year_before():
    value = _value_of("prior(revenue) * (1 + growth)", {"growth": 0.1, "revenue": 999}, {"revenue": 100})
    assert value == pytest.approx(110)


@pytest.mark.parametrize(
    ("text", "values", "prior"),
    [
        ("a + b", {"a": 1}, {}),
        ("prior(a) + a", {"a": 1}, {}),
        ("a / b", {"a": 1, "b": 0}, {}),
        ("a / (b - b)", {"a": 1, "b": 2}, {}),
        ("1 / 0", {}, {}),
    ],
)
def test_a_missing_value_gives_none(text, values, prior):
    assert _value_of(text, values, prior) is None


@pytest.mark.parametrize("text", ["0 / a", "a - a"])
def test_a_zero_that_was_computed_stays_zero(text):
    value = _value_of(text, {"a": 5})
    assert value == 0.0
    assert value is not None


@pytest.mark.parametrize(
    ("text", "position"),
    [
        ("", 1),
        ("   ", 4),
        ("a +", 4),
        ("a $ b", 3),
        ("(a + b", 7),
        ("a + b)", 6),
        ("a b", 3),
        ("a b $", 3),
        ("prior(a + b)", 9),
        ("prior(2)", 7),
        ("prior()", 7),
        ("prior(a", 8),
        ("prior", 6),
        ("prior + 1", 7),
        ("prior(prior)", 7),
        ("Revenue", 1),
        ("sum(a)", 4),
        ("1e5", 2),
        ("+a", 1),
        ("a + * b", 5),
        ("a ^ 2", 3),
        ("a % b", 3),
        ("a.b", 2),
        ("1,000", 2),
        (".5", 1),
        ("5.", 2),
        ("_a", 1),
        ("2a", 2),
    ],
)
def test_a_malformed_formula_names_the_position(text, position):
    with pytest.raises(FormulaError) as raised:
        parse(text)
    assert raised.value.position == position
    assert str(raised.value).endswith(f"at position {position}")


@pytest.mark.parametrize(("text", "expected"), [("1 + 2 * 3", 7), ("(1 + 2) * 3", 9)])
def test_multiplication_binds_before_addition(text, expected):
    assert _value_of(text, {}) == expected


@pytest.mark.parametrize(("text", "expected"), [("8 / 4 / 2", 1), ("2 - 3 - 4", -5)])
def test_operators_of_one_rank_apply_from_the_left(text, expected):
    assert _value_of(text, {}) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("-a * b", -6), ("a * -b", -6), ("-(a + b)", -5), ("a - -b", 5), ("--a", 2)],
)
def test_a_minus_may_stand_before_any_operand(text, expected):
    assert _value_of(text, {"a": 2, "b": 3}) == expected


@pytest.mark.parametrize(("text", "expected"), [("0.5 * a", 2), ("12", 12)])
def test_a_number_may_have_a_fraction(text, expected):
    assert _value_of(text, {"a": 4}) == expected


def test_spacing_does_not_change_a_formula():
    assert parse("a+b") == parse(" a +\n\tb ")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("prior(revenue) * (1 + growth) + revenue", ("revenue", "growth")), ("2 * 3", ())],
)
def test_the_names_are_listed_once_in_the_order_of_first_use(text, expected):
    assert names(parse(text)) == expected


def test_a_formula_does_not_change():
    formula = parse("a + b")
    with pytest.raises(dataclasses.FrozenInstanceError):
        formula.operator = "-"

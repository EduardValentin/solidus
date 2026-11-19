import pytest

from research_data.domain import expressions
from research_data.domain.expressions import ExpressionError, Term


def test_formula_is_a_signed_sum_of_concepts():
    text = "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense"
    assert expressions.parse(text) == (Term(1, "us-gaap:GrossProfit"),
                                       Term(-1, "us-gaap:SellingGeneralAndAdministrativeExpense"))
    values = {"us-gaap:GrossProfit": 19_911e6, "us-gaap:SellingGeneralAndAdministrativeExpense": 16_114e6}
    assert expressions.evaluate(text, values) == 3_797e6


def test_missing_input_gives_none_not_zero():
    assert expressions.evaluate("us-gaap:A + us-gaap:B", {"us-gaap:A": 1.0}) is None


@pytest.mark.parametrize("bad", ["", "GrossProfit", "us-gaap:A * 2", "us-gaap:A -", "3797"])
def test_anything_but_signed_concepts_is_rejected(bad):
    with pytest.raises(ExpressionError):
        expressions.parse(bad)

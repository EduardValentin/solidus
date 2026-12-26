import pytest

from solidus.figures.facade import conclusion, VERDICT_JUDGMENTS


def test_both_passing_gives_investable():
    assert conclusion("passes", "passes") == "investable"


@pytest.mark.parametrize(("business_fundamentals", "management"), [
    ("fails", "passes"), ("passes", "fails"), ("fails", "fails"),
])
def test_either_judgment_failing_gives_uninvestable(business_fundamentals, management):
    assert conclusion(business_fundamentals, management) == "uninvestable"


@pytest.mark.parametrize(("business_fundamentals", "management"), [("good", "passes"), ("passes", "")])
def test_a_value_that_is_not_a_judgment_is_refused(business_fundamentals, management):
    assert VERDICT_JUDGMENTS == ("passes", "fails")
    with pytest.raises(ValueError, match="use passes or fails"):
        conclusion(business_fundamentals, management)

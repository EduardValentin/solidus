from solidus.figures.facade import case_order_warnings
from solidus.kernel.facade import ProjectedYear, TreeProjection


def _case(name, share_price):
    years = tuple(ProjectedYear(year, {}) for year in range(2027, 2032))
    return TreeProjection(name, years, 0.0, share_price, None if share_price is None else 1.0)


def _warnings(**share_prices):
    return case_order_warnings({name: _case(name, price) for name, price in share_prices.items()})


def _above(lower, higher):
    return f"the {lower} case ends FY2031 at a higher share price than the {higher} case"


def _loss(case):
    return f"the {case} case ends FY2031 with a loss, so it has no share price and no yearly return"


def test_cases_in_order_give_no_warning():
    assert _warnings(bull=300.0, base=200.0, bear=200.0) == []


def test_a_bear_case_above_the_base_case_is_named():
    assert _warnings(bull=300.0, base=100.0, bear=200.0) == [_above("bear", "base")]


def test_every_pair_of_valued_cases_is_compared():
    assert _warnings(bear=300.0, base=200.0, bull=100.0) == [
        _above("base", "bull"), _above("bear", "bull"), _above("bear", "base"),
    ]
    assert _warnings(bear=200.0, bull=100.0) == [_above("bear", "bull")]


def test_a_case_ending_with_a_loss_is_named():
    assert _warnings(bull=None, base=100.0, bear=200.0) == [_above("bear", "base"), _loss("bull")]

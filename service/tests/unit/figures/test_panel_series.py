import pytest

from solidus.figures.facade import index_100, share_of_total, yoy_growth


def test_growth_on_the_year_before():
    assert yoy_growth([120.0, 90.0], [100.0, 100.0]) == pytest.approx([20.0, -10.0])


def test_growth_is_empty_when_a_year_is_missing_or_not_positive():
    assert yoy_growth([None, 5.0, 5.0, 5.0], [1.0, None, 0.0, -2.0]) == [None, None, None, None]


def test_share_of_the_total():
    assert share_of_total([[30.0, 1.0], [70.0, 3.0]]) == [[30.0, 25.0], [70.0, 75.0]]


def test_share_is_empty_where_one_series_is_missing():
    assert share_of_total([[30.0, None, 1.0], [70.0, 3.0, -1.0]]) == [[30.0, None, None], [70.0, None, None]]


def test_an_index_starts_at_100():
    assert index_100([None, 50.0, 75.0]) == [None, 100.0, 150.0]


def test_an_index_keeps_a_missing_value_empty():
    assert index_100([50.0, None, 25.0]) == [100.0, None, 50.0]
    assert index_100([0.0, 5.0]) == [None, None]

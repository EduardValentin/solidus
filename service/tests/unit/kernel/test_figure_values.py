import dataclasses
from datetime import date

import pytest

from solidus.kernel.facade import PERIOD_TYPES, FigureAddress, FigureSeries


def test_an_address_is_a_value():
    first = FigureAddress("NKE", "line_item", "revenue", "FY")
    second = FigureAddress("NKE", "line_item", "revenue", "FY")

    assert first == second
    assert {first: "found"}[second] == "found"
    with pytest.raises(dataclasses.FrozenInstanceError):
        first.name = "cost_of_revenue"


def test_the_period_types_come_in_their_order():
    assert PERIOD_TYPES == ("FY", "Q", "TTM")


def test_a_series_without_points_is_what_a_listing_holds():
    address = FigureAddress("NKE", "line_item", "revenue", "FY")

    assert FigureSeries(address, "Revenue", "USD", ()).points == ()
    assert FigureSeries(address, "Revenue", "USD", ()) == FigureSeries(address, "Revenue", "USD", ())

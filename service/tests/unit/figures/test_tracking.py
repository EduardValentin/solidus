import pytest

from solidus.figures.facade import tolerance_of, TRACKING_STATUSES, tracking_status


def test_within_the_tolerance_is_on_track():
    assert tracking_status(1000.0, 1040.0, "USD") == "on_track"
    assert tracking_status(1000.0, 960.0, "USD", "lower") == "on_track"


def test_better_by_more_than_the_tolerance_is_ahead():
    assert tracking_status(1000.0, 1051.0, "USD") == "ahead"


def test_worse_by_more_than_the_tolerance_is_behind():
    assert tracking_status(1000.0, 949.0, "USD") == "behind"


@pytest.mark.parametrize(("assumed", "reported"), [(None, 10.0), (10.0, None), (None, None)])
def test_a_missing_value_is_no_data(assumed, reported):
    assert tracking_status(assumed, reported, "USD") == "no_data"


def test_a_percentage_is_judged_in_points():
    assert tolerance_of(40.0, "percent") == 1.0
    assert tracking_status(40.0, 41.0, "percent") == "on_track"
    assert tracking_status(40.0, 41.5, "percent") == "ahead"
    assert tracking_status(40.0, 38.5, "percent") == "behind"


def test_lower_is_better_turns_the_direction():
    assert tracking_status(100.0, 90.0, "shares", "lower") == "ahead"
    assert tracking_status(100.0, 110.0, "shares", "lower") == "behind"


@pytest.mark.parametrize("unit", ["USD", "percent"])
def test_an_assumed_zero_is_on_track_only_when_matched(unit):
    assert tolerance_of(0.0, unit) == 0.0
    assert tracking_status(0.0, 0.0, unit) == "on_track"
    assert tracking_status(0.0, 0.001, unit) == "ahead"
    assert tracking_status(0.0, -0.001, unit) == "behind"


def test_a_negative_assumed_value_uses_its_absolute_size():
    assert tolerance_of(-200.0, "USD") == 10.0
    assert tracking_status(-200.0, -191.0, "USD") == "on_track"
    assert tracking_status(-200.0, -189.0, "USD") == "ahead"
    assert tracking_status(-200.0, -211.0, "USD") == "behind"


def test_the_edge_of_the_tolerance_is_on_track():
    assert tracking_status(1000.0, 1050.0, "USD") == "on_track"
    assert tracking_status(1000.0, 950.0, "USD") == "on_track"
    assert 2.2 - 1.2 > 1.0
    assert tracking_status(1.2, 2.2, "percent") == "on_track"


def test_every_status_is_listed():
    assert TRACKING_STATUSES == ("ahead", "on_track", "behind", "no_data")

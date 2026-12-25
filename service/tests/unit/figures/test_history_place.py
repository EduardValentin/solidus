import pytest

from solidus.figures.facade import place, Place


def test_the_lowest_median_and_highest():
    assert place([3.0, 9.0, 1.0, 5.0]) == Place(lowest=1.0, median=4.0, highest=9.0, position="above_median")


@pytest.mark.parametrize(
    "values,position",
    [
        ([5.0, 9.0, 1.0], "lowest"),
        ([1.0, 5.0, 9.0, 3.0, 7.0, 2.0], "below_median"),
        ([1.0, 9.0, 5.0], "at_median"),
        ([1.0, 9.0, 3.0, 7.0], "above_median"),
        ([1.0, 5.0, 9.0], "highest"),
        ([9.0, 1.0, 1.0, 1.0], "lowest"),
    ],
)
def test_the_position_of_the_last_value(values, position):
    assert place(values).position == position


def test_equal_values_sit_at_the_median():
    assert place([4.0, 4.0, 4.0]) == Place(lowest=4.0, median=4.0, highest=4.0, position="at_median")

from datetime import date

from solidus.kernel.facade import YearEndChange

DECEMBER_TO_MARCH = YearEndChange(2021, date(2021, 12, 31), 2023, date(2022, 4, 1), date(2023, 3, 31))


def test_the_sentence_names_the_move_and_the_transition_period():
    assert DECEMBER_TO_MARCH.sentence == (
        "The fiscal year end moved from 31 December to 31 March. The transition period, 1 Jan 2022 to 31 Mar 2022, "
        "lies between FY2021 and FY2023 and is part of neither. No growth of annual figures is given across it.")


def test_a_year_that_follows_straight_on_leaves_no_transition_period():
    change = YearEndChange(2021, date(2021, 12, 31), 2022, date(2022, 1, 1), date(2022, 12, 17))

    assert change.transition is None
    assert change.sentence == ("The fiscal year end moved from 31 December to 17 December between FY2021 and FY2022. "
                               "No growth of annual figures is given across the change.")
    assert change.short_sentence == (
        "The year end moved between FY2021 and FY2022, so no growth is given from one to the other.")


def test_a_change_lies_between_two_days_on_either_side_of_the_first_new_year():
    assert DECEMBER_TO_MARCH.lies_between(date(2021, 12, 31), date(2023, 3, 31))
    assert not DECEMBER_TO_MARCH.lies_between(date(2020, 12, 31), date(2021, 12, 31))
    assert not DECEMBER_TO_MARCH.lies_between(date(2023, 3, 31), date(2024, 3, 31))

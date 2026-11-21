from research_data.domain.year_range import YearRange


def test_a_year_range_without_another_leaves_the_years_on_both_sides():
    assert YearRange(None, None).without(YearRange(2020, 2022)) == [YearRange(None, 2019), YearRange(2023, None)]

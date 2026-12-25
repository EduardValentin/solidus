from solidus.kernel.facade import FigureAddress, FigurePoint, FigureSeries
from solidus.projections.usecases.tracking import judged_periods

BASE = 2026
ASSUMED = (100.0, 200.0, 300.0, 400.0, 500.0)
NOTHING_SINCE_THE_BASE = "nothing was reported after FY2026"


def series(period_type, *points):
    address = FigureAddress("ALFA", "line_item", "revenue", period_type)
    return FigureSeries(address, "Revenue", "USD", tuple(
        FigurePoint(fiscal_year, quarter, None, value, "resolved") for fiscal_year, quarter, value in points))


def annual(*values):
    return series("FY", *((fiscal_year, None, value) for fiscal_year, value in values))


def judged(annual_series=None, trailing_series=None):
    return judged_periods(ASSUMED, BASE, annual_series, trailing_series, "USD", "higher")


def test_the_latest_completed_year_since_the_base_year_is_compared():
    answer = judged(annual((2027, 10.0), (2028, 201.0), (2029, None), (2032, 900.0)))

    assert answer["completed"] == {"fiscal_year": 2028, "assumed": 200.0, "reported": 201.0, "status": "on_track"}
    assert (answer["status"], answer["reason"], answer["in_progress"]) == ("on_track", "", None)


def test_a_year_before_the_base_year_is_ignored():
    answer = judged(annual((2025, 100.0), (2026, 100.0)), series("TTM", (2026, 2, 100.0)))

    assert (answer["completed"], answer["in_progress"], answer["status"]) == (None, None, "no_data")


def test_a_year_in_progress_is_judged_on_its_trailing_twelve_months():
    trailing = series("TTM", (2027, 3, 1.0), (2028, 1, 150.0), (2028, 2, 250.0), (2028, 3, None))

    answer = judged(annual((2027, 100.0)), trailing)

    assert answer["in_progress"] == {"fiscal_year": 2028, "fiscal_quarter": 2, "assumed": 200.0, "reported": 250.0,
                                     "status": "ahead", "in_progress": True}
    assert (answer["completed"]["status"], answer["status"]) == ("on_track", "on_track")


def test_a_year_in_progress_is_counted_when_no_year_is_completed():
    answer = judged(trailing_series=series("TTM", (2027, 1, 50.0)))

    assert (answer["completed"], answer["status"], answer["reason"]) == (None, "behind", "")


def test_a_fourth_quarter_trailing_value_is_not_a_year_in_progress():
    answer = judged(annual((2027, 100.0)), series("TTM", (2028, 4, 200.0)))

    assert answer["in_progress"] is None


def test_a_trailing_value_of_a_completed_year_is_not_a_year_in_progress():
    answer = judged(annual((2028, 200.0)), series("TTM", (2028, 3, 200.0), (2027, 3, 100.0)))

    assert answer["in_progress"] is None


def test_nothing_reported_since_the_base_year_reads_no_data():
    assert judged(annual((2026, 100.0), (2027, None))) == {
        "status": "no_data", "reason": NOTHING_SINCE_THE_BASE, "completed": None, "in_progress": None}


def test_a_year_without_an_assumed_value_reads_no_data():
    answer = judged_periods((), BASE, annual((2027, 100.0)), None, "USD", "higher")

    assert answer["completed"] == {"fiscal_year": 2027, "assumed": None, "reported": 100.0, "status": "no_data"}
    assert (answer["status"], answer["reason"]) == ("no_data", "")

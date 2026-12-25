from solidus.kernel.written_periods import written_period, WrittenPeriod


def test_a_year_and_a_quarter_are_read_and_anything_else_is_not():
    assert written_period("FY2026") == WrittenPeriod("FY", 2026, None)
    assert written_period("FY2026 Q4") == WrittenPeriod("Q", 2026, 4)
    for text in ("2026", "FY26", "FY2026 Q5", "FY2026Q4", "Q4 FY2026", "FY2026 Q4 ", ""):
        assert written_period(text) is None

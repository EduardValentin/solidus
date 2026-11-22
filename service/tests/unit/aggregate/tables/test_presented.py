from datetime import date

from research_data.aggregate.tables.presented import statement_as_presented
from research_data.domain.records import FiledRow, Period

FISCAL_2026 = Period(date(2025, 6, 1), date(2026, 5, 31))
FISCAL_2025 = Period(date(2024, 6, 1), date(2025, 5, 31))
FOURTH_QUARTER_2026 = Period(date(2026, 3, 1), date(2026, 5, 31))
THIRD_QUARTER_2026 = Period(date(2025, 12, 1), date(2026, 2, 28))
NIKE = "NIKE, Inc."
INDENT = "  "


def row(position, label, values, depth=1, unit="USD", negated=False, statement="income"):
    return [FiledRow(statement, position, depth, f"nke:Line{position}", label, False, period, value, negated, unit)
            for period, value in values.items()]


def nike_income_statement():
    return [
        *row(1, "Revenues", {FISCAL_2026: 46_398e6, FISCAL_2025: 46_309e6, FOURTH_QUARTER_2026: 11_100e6}),
        *row(2, "Cost of sales", {FISCAL_2026: 26_487e6, FISCAL_2025: 26_519e6}),
        *row(3, "Gross profit", {FISCAL_2026: 19_911e6, FISCAL_2025: 19_790e6}),
        *row(4, "Demand creation expense", {FISCAL_2026: 4_754e6, FISCAL_2025: 4_687e6}),
        *row(5, "Diluted (in dollars per share)", {FISCAL_2026: 2.17, FISCAL_2025: 2.16}, unit="USD/shares"),
        *row(6, "Diluted (in shares)", {FISCAL_2026: 1_487.3e6, FISCAL_2025: 1_502.0e6}, unit="shares"),
    ]


def texts(table):
    return [[cell.text for cell in r] for r in table.rows]


def test_rows_keep_the_companys_order_and_wording():
    table = statement_as_presented("income", nike_income_statement(), NIKE)

    assert [r[0] for r in texts(table)][:4] == ["Revenues", "Cost of sales", "Gross profit", "Demand creation expense"]
    assert texts(table)[0][1] == "46,398"


def test_columns_are_the_latest_year_and_the_one_before_headed_by_period_end():
    rows = [*nike_income_statement(), *row(7, "Quarterly revenues", {THIRD_QUARTER_2026: 11_000e6})]
    table = statement_as_presented("income", rows, NIKE)

    assert table.columns == ("", "Year ended 31 May 2026", "Year ended 31 May 2025")
    assert texts(table)[0] == ["Revenues", "46,398", "46,309"]
    assert "Quarterly revenues" not in [r[0] for r in texts(table)]


def test_a_balance_sheet_column_is_headed_by_its_date():
    rows = row(1, "Cash and equivalents", {Period(None, date(2026, 5, 31)): 8_000e6,
                                           Period(None, date(2025, 5, 31)): 9_000e6}, statement="balance")
    table = statement_as_presented("balance", rows, NIKE)

    assert table.columns == ("", "31 May 2026", "31 May 2025")
    assert table.name == "balance_sheet_as_presented"
    assert table.title == "Balance sheet as presented by NIKE, Inc. (millions of US dollars)"


def test_a_nested_row_is_indented():
    rows = [*row(1, "Revenues", {FISCAL_2026: 1e6}),
            *row(2, "Footwear", {FISCAL_2026: 1e6}, depth=2),
            *row(3, "Men's", {FISCAL_2026: 1e6}, depth=3)]
    table = statement_as_presented("income", rows, NIKE)

    assert [r[0] for r in texts(table)] == ["Revenues", f"{INDENT}Footwear", f"{INDENT}{INDENT}Men's"]


def test_per_share_and_share_rows_keep_their_own_format():
    table = statement_as_presented("income", nike_income_statement(), NIKE)

    assert texts(table)[4] == ["Diluted (in dollars per share)", "2.17", "2.16"]
    assert texts(table)[5] == ["Diluted (in shares)", "1,487.3", "1,502.0"]
    assert table.title == ("Income statement as presented by NIKE, Inc. "
                           "(millions of US dollars, US dollars per share and millions of shares)")


def test_a_row_in_another_unit_or_without_values_is_left_out():
    rows = [*row(1, "Revenues", {FISCAL_2026: 1e6, FISCAL_2025: 1e6}),
            *row(2, "Effective tax rate", {FISCAL_2026: 0.18}, unit="pure"),
            FiledRow("income", 3, 1, "nke:Old", "Old line", False, Period(date(2023, 6, 1), date(2024, 5, 31)),
                     5e6, False, "USD")]
    table = statement_as_presented("income", rows, NIKE)

    assert [r[0] for r in texts(table)] == ["Revenues"]


def test_a_negated_row_is_shown_with_its_sign_flipped():
    rows = row(1, "Interest expense (income), net", {FISCAL_2026: -100e6, FISCAL_2025: 50e6}, negated=True)
    table = statement_as_presented("income", rows, NIKE)

    assert texts(table)[0][1:] == ["100", "-50"]


def test_a_statement_the_report_does_not_have_gives_an_empty_table_with_a_note():
    table = statement_as_presented("cash_flow", [], NIKE)

    assert table.name == "cash_flow_as_presented"
    assert table.rows == ()
    assert table.notes == ("The latest annual report has no cash flow statement the service could read.",)


def test_a_year_column_never_takes_a_quarter_that_ends_on_the_year_end():
    rows = [*row(1, "Revenues", {FISCAL_2026: 46_398e6, FISCAL_2025: 46_309e6}),
            *row(2, "Restructuring", {FOURTH_QUARTER_2026: 50e6, FISCAL_2025: 70e6})]
    table = statement_as_presented("income", rows, NIKE)

    assert texts(table)[1] == ["Restructuring", "—", "70"]


def test_a_year_column_never_takes_a_period_longer_than_a_fiscal_year():
    two_years = Period(date(2024, 6, 1), date(2026, 5, 31))
    rows = row(1, "Revenues", {FISCAL_2026: 46_398e6, FISCAL_2025: 46_309e6, two_years: 92_707e6})
    table = statement_as_presented("income", rows, NIKE)

    assert texts(table)[0] == ["Revenues", "46,398", "46,309"]


def test_a_period_shorter_than_a_fiscal_year_is_named_in_a_note_and_not_shown():
    transition = Period(date(2026, 6, 1), date(2027, 4, 30))
    assert transition.days == 333
    rows = row(1, "Revenues", {transition: 40_000e6, FISCAL_2026: 46_398e6, FISCAL_2025: 46_309e6})
    table = statement_as_presented("income", rows, NIKE)

    assert texts(table)[0] == ["Revenues", "46,398", "46,309"]
    assert table.notes == ("The latest annual report covers a period shorter than a fiscal year, which is not shown.",)


def test_a_statement_of_whole_fiscal_years_has_no_note():
    assert statement_as_presented("income", nike_income_statement(), NIKE).notes == ()

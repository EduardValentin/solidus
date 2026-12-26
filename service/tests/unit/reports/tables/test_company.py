from datetime import date

import pytest

from solidus.reports.tables.company import (
    balance_sheet,
    cash_flow,
    cash_spent,
    compound_growth,
    growth,
    income_statement,
    quarter_results,
    quarterly_results,
    returns,
    unresolved_line_items,
)
from solidus.reports.tables.model import render, RowFigure
from solidus.kernel.facade import CompanyData, YearEndChange
from solidus.kernel.records import LineItemValue, MetricValue

YEAR_END = {2023: date(2023, 8, 31), 2024: date(2024, 8, 31), 2025: date(2025, 8, 31), 2026: date(2026, 8, 31)}
MILLION = 1_000_000.0


def fy(item, year, value, status="resolved", expression=None, detail=""):
    return LineItemValue(item, "FY", year, None, YEAR_END[year], value, status, expression, detail)


def quarter(item, year, number, value, status="resolved"):
    return LineItemValue(item, "Q", year, number, date(year, 3 * number - 1 if number < 4 else 8, 28),
                         value, status, None, "")


def fy_metric(name, year, value, not_reported=()):
    return MetricValue(name, "FY", year, None, value, (), tuple(not_reported))


def quarter_metric(name, year, number, value):
    return MetricValue(name, "Q", year, number, value, ())


def data(values=(), metrics=(), labels=None):
    return CompanyData("ACME", "Acme Corp", list(values), list(metrics), labels or {})


INCOME_TITLE = "Income statement (millions of US dollars, except percentages, share counts and per-share amounts)"


def texts(table):
    return [[cell.text for cell in row] for row in table.rows]


def test_the_income_statement_has_one_column_for_each_fiscal_year_oldest_first():
    table = income_statement(data(
        [fy("revenue", 2026, 120 * MILLION), fy("revenue", 2025, 100 * MILLION)],
        [fy_metric("revenue_growth_pct", 2026, 20.0), fy_metric("revenue_growth_pct", 2025, None)],
    ))

    assert table.columns[1:] == ("FY2025", "FY2026")
    assert table.title == INCOME_TITLE
    assert texts(table)[0] == ["Revenue", "100", "120"]
    assert texts(table)[1] == ["Revenue growth against the prior year", "—", "20.0%"]


def test_a_line_not_reported_in_any_year_is_left_out_and_named_in_a_note():
    table = income_statement(data([
        fy("revenue", 2025, MILLION), fy("revenue", 2026, MILLION),
        *[fy(item, year, None, "not_reported")
          for item in ("research_development", "sales_marketing") for year in (2025, 2026)],
        fy("general_admin", 2025, None, "not_reported"), fy("general_admin", 2026, MILLION),
    ]))

    names = [row[0].text for row in table.rows]
    assert "Research and development" not in names
    assert "General and administrative" in names
    assert table.notes == ("Not reported by the company: research and development, sales and marketing.",)


def test_a_computed_line_is_marked_and_explained_in_the_companys_words():
    expression = "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense"
    table = income_statement(data(
        [fy("operating_income", 2026, 5 * MILLION, "computed", expression)],
        labels={"us-gaap:GrossProfit": "Gross profit",
                "us-gaap:SellingGeneralAndAdministrativeExpense": "Total selling and administrative expense"},
    ))

    assert "Operating income (computed)" in [row[0].text for row in table.rows]
    assert table.notes == ("Operating income is computed from lines the company reports: "
                           "Gross profit - Total selling and administrative expense.",)


def test_a_concept_without_a_label_is_shown_as_its_name_split_into_words():
    table = income_statement(data([fy("operating_income", 2026, MILLION, "computed",
                                      "us-gaap:GrossProfit - us-gaap:OperatingExpenses")]))

    assert table.notes == ("Operating income is computed from lines the company reports: "
                           "Gross profit - Operating expenses.",)


def test_a_single_concept_mapping_is_not_called_computed():
    table = income_statement(data([fy("revenue", 2026, MILLION, "computed", "us-gaap:Revenues")]))

    assert texts(table)[0][0] == "Revenue"
    assert table.notes == ()


def test_split_restated_share_counts_are_explained_once():
    table = income_statement(data([
        fy("diluted_shares", 2025, 400 * MILLION, "computed", "us-gaap:WeightedAverage", "restated for a 4-for-1 split"),
        fy("diluted_shares", 2026, 100 * MILLION, "resolved"),
    ]))

    assert table.notes == ("Share counts from before a share split are restated on today's share basis.",)
    assert texts(table)[-2][1:] == ["400.0", "100.0"]


def test_a_metric_that_counted_an_input_as_zero_says_so():
    table = balance_sheet(data(
        [fy("cash", 2026, MILLION)],
        [fy_metric("net_debt", 2026, 0.0, ("short_term_investments",))],
    ))

    assert table.notes == ("Net debt counts short-term investments as zero in FY2026, "
                           "because the company does not report that line.",)


def test_an_unresolved_line_reads_as_a_dash_and_a_mismatch_hides_its_value():
    table = balance_sheet(data([fy("cash", 2025, None, "unmapped"), fy("cash", 2026, 9.0, "mismatch")]))

    assert texts(table)[0] == ["Cash and cash equivalents", "—", "—"]


def test_the_annual_tables_list_their_rows_in_order():
    empty = data([fy("revenue", 2026, MILLION)])

    assert len(income_statement(empty).rows) == 19
    assert len(balance_sheet(empty).rows) == 23
    assert len(cash_flow(empty).rows) == 12
    assert len(returns(empty).rows) == 9
    assert len(growth(empty).rows) == 5
    assert len(cash_spent(empty).rows) == 10


def test_compound_growth_names_the_years_it_covers():
    metrics = [fy_metric("revenue_growth_3y_pct", 2026, 10.0), fy_metric("revenue_growth_5y_pct", 2026, 8.0),
               fy_metric("revenue_growth_window_pct", 2026, 7.5), fy_metric("revenue_growth_3y_pct", 2025, 99.0)]
    table = compound_growth(data([fy("revenue", 2024, MILLION), fy("revenue", 2026, MILLION)], metrics))

    assert table.columns[1:] == ("3 years to FY2026", "5 years to FY2026", "FY2024 to FY2026")
    assert texts(table)[0][1:] == ["10.0%", "8.0%", "7.5%"]
    assert len(table.rows) == 5


def test_quarterly_results_show_the_latest_eight_quarters():
    values = [quarter("revenue", year, number, MILLION * number)
              for year in (2024, 2025, 2026) for number in (1, 2, 3, 4)]
    table = quarterly_results(data(values))

    assert len(table.columns) == 9
    assert table.columns[1] == "FY2025 Q1"
    assert table.columns[-1] == "FY2026 Q4"
    assert texts(table)[0][1:3] == ["1", "2"]


def test_one_quarter_is_shown_beside_the_same_quarter_a_year_earlier():
    values = [quarter("revenue", 2026, 1, 120 * MILLION), quarter("revenue", 2025, 1, 100 * MILLION)]
    metrics = [quarter_metric("revenue_growth_pct", 2026, 1, 20.0)]
    table = quarter_results(data(values, metrics), "FY2026Q1")

    assert table.columns[1:] == ("FY2026 Q1, ended 28 Feb 2026", "FY2025 Q1, ended 28 Feb 2025")
    assert texts(table)[0] == ["Revenue", "120", "100"]
    assert texts(table)[1] == ["Revenue growth against the prior year", "20.0%", "—"]
    assert len(table.rows) == 13


def test_a_quarter_that_is_not_stored_is_refused():
    with pytest.raises(ValueError, match="FY2027Q1 is not a stored quarter of ACME"):
        quarter_results(data([quarter("revenue", 2026, 1, MILLION)]), "FY2027Q1")


def test_unresolved_line_items_list_the_problem_and_the_years_without_figures():
    table = unresolved_line_items(data([
        fy("cash", 2024, None, "unmapped"), fy("cash", 2025, None, "unmapped"), fy("cash", 2026, MILLION),
        fy("goodwill", 2026, 5.0, "mismatch"),
        fy("revenue", 2026, MILLION),
    ]))

    assert table.columns == ("Line item", "Problem", "Fiscal years")
    assert texts(table) == [["Cash and cash equivalents", "no source found", "FY2024, FY2025"],
                            ["Goodwill", "differs from the filed statement", "FY2026"]]
    assert table.figures == ()


def test_the_problems_of_a_line_item_are_joined_in_the_order_its_statuses_first_occur():
    table = unresolved_line_items(data([
        fy("operating_income", 2024, MILLION, status="mismatch"),
        fy("operating_income", 2025, MILLION, status="unmapped"),
    ]))

    [row] = table.rows
    assert row[1].text == "differs from the filed statement; no source found"


def test_unresolved_line_items_with_nothing_unresolved_say_so():
    table = unresolved_line_items(data([fy("revenue", 2026, MILLION)]))

    assert table.rows == ()
    assert table.notes == ("Every line item is resolved.",)


def test_the_same_data_renders_the_same_text():
    company = data([fy("revenue", 2026, MILLION)])

    assert render(income_statement(company)) == render(income_statement(company))


def test_no_table_text_contains_a_tag_name():
    expression = "us-gaap:GrossProfit - us-gaap:OperatingExpenses"
    values = [fy("operating_income", 2026, MILLION, "computed", expression), fy("cash", 2025, None, "unmapped"),
              fy("research_development", 2026, None, "not_reported"), quarter("revenue", 2026, 1, MILLION),
              quarter("revenue", 2025, 1, MILLION)]
    company = data(values, [fy_metric("net_debt", 2026, 0.0, ("short_term_investments",))])
    tables = [income_statement(company), balance_sheet(company), cash_flow(company), returns(company),
              growth(company), compound_growth(company), cash_spent(company), quarterly_results(company),
              quarter_results(company, "FY2026Q1"), unresolved_line_items(company)]

    for table in tables:
        text = [table.title, *table.columns, *table.notes, *(cell.text for row in table.rows for cell in row)]
        assert not [t for t in text if "us-gaap:" in t or "_" in t]


def test_a_fourth_quarter_share_count_that_is_computed_but_not_split_has_no_split_note():
    table = quarter_results(data([
        quarter("diluted_shares", 2026, 4, 100 * MILLION, "computed"),
        quarter("diluted_shares", 2025, 4, 98 * MILLION),
    ]), "FY2026Q4")

    assert table.notes == ()


def test_each_table_title_states_the_unit_of_its_rows():
    company = data([fy("revenue", 2026, MILLION), quarter("revenue", 2026, 1, MILLION)])

    assert [t.title for t in (
        income_statement(company), balance_sheet(company), cash_flow(company), returns(company), growth(company),
        cash_spent(company), compound_growth(company), quarterly_results(company),
    )] == [
        INCOME_TITLE,
        "Balance sheet (millions of US dollars)",
        "Cash flow (millions of US dollars, except percentages)",
        "Returns and leverage (percentages, ratios and millions of US dollars)",
        "Growth against the prior year (percent)",
        "Where the cash went (millions of US dollars, except share counts)",
        "Compound annual growth (percent per year)",
        "Quarterly results (millions of US dollars, except percentages and per-share amounts)",
    ]
    assert quarter_results(company, "FY2026Q1").title == (
        "FY2026 Q1 results (millions of US dollars, except percentages, share counts and per-share amounts)")


def test_a_balance_line_not_reported_in_any_year_is_left_out_and_named_in_a_note():
    table = balance_sheet(data([
        fy("cash", 2025, MILLION), fy("cash", 2026, MILLION),
        fy("other_equity", 2025, None, "not_reported"), fy("other_equity", 2026, None, "not_reported"),
    ]))

    assert "Other equity" not in [row[0].text for row in table.rows]
    assert table.notes == ("Not reported by the company: other equity.",)


SECOND_FORMULA = "us-gaap:AccruedLiabilitiesCurrent + us-gaap:IncomeTaxesPayable"
THIRD_FORMULA = "us-gaap:AccruedLiabilitiesCurrent + us-gaap:OtherLiabilities"
FORMULA_LABELS = {"us-gaap:AccruedLiabilitiesCurrent": "Accrued liabilities",
                  "us-gaap:IncomeTaxesPayable": "Income taxes payable",
                  "us-gaap:OtherLiabilities": "Other liabilities lines"}


def other_liabilities_over(formulas_by_year):
    return balance_sheet(data(
        [fy("other_liabilities", year, MILLION, "computed", formula) for year, formula in formulas_by_year.items()],
        labels=FORMULA_LABELS,
    ))


def test_a_row_with_two_formulas_gets_one_note_for_each_naming_its_years():
    table = other_liabilities_over({2024: SECOND_FORMULA, 2025: SECOND_FORMULA, 2026: THIRD_FORMULA})

    assert table.notes == (
        "Other liabilities (FY2024 to FY2025) is computed from lines the company reports: "
        "Accrued liabilities + Income taxes payable.",
        "Other liabilities (FY2026) is computed from lines the company reports: "
        "Accrued liabilities + Other liabilities lines.",
    )


def test_a_row_with_one_formula_has_a_note_without_years():
    table = other_liabilities_over({2024: SECOND_FORMULA, 2025: SECOND_FORMULA})

    assert table.notes == ("Other liabilities is computed from lines the company reports: "
                           "Accrued liabilities + Income taxes payable.",)


def test_a_formula_over_columns_that_are_not_next_to_each_other_joins_them():
    table = other_liabilities_over({2023: SECOND_FORMULA, 2024: SECOND_FORMULA, 2025: THIRD_FORMULA,
                                    2026: SECOND_FORMULA})

    assert table.notes[0].startswith("Other liabilities (FY2023 to FY2024 and FY2026) is computed")
    assert table.notes[1].startswith("Other liabilities (FY2025) is computed")


def test_a_formula_that_does_not_cover_every_column_names_its_columns_even_when_it_is_the_only_one():
    table = balance_sheet(data(
        [fy("other_liabilities", 2023, MILLION, "computed", SECOND_FORMULA),
         fy("other_liabilities", 2024, MILLION, "computed", SECOND_FORMULA),
         fy("other_liabilities", 2025, MILLION, "resolved", "us-gaap:OtherLiabilities")],
        labels=FORMULA_LABELS,
    ))

    assert table.notes == ("Other liabilities (FY2023 to FY2024) is computed from lines the company reports: "
                           "Accrued liabilities + Income taxes payable.",)


def test_a_computed_row_with_no_value_in_one_column_names_the_years_it_is_computed_for():
    table = balance_sheet(data(
        [fy("total_assets", year, MILLION) for year in (2023, 2024, 2025)]
        + [fy("other_liabilities", 2023, MILLION, "computed", SECOND_FORMULA),
           fy("other_liabilities", 2024, MILLION, "computed", SECOND_FORMULA)],
        labels=FORMULA_LABELS,
    ))

    assert table.columns[1:] == ("FY2023", "FY2024", "FY2025")
    assert table.notes == ("Other liabilities (FY2023 to FY2024) is computed from lines the company reports: "
                           "Accrued liabilities + Income taxes payable.",)


def test_each_row_names_its_figure():
    table = income_statement(data(
        [fy("revenue", 2026, MILLION), fy("research_development", 2026, None, "not_reported"),
         fy("general_admin", 2026, MILLION)],
        [fy_metric("revenue_growth_pct", 2026, 20.0)],
    ))

    assert len(table.row_figures) == len(table.rows)
    named = dict(zip([row[0].text for row in table.rows], table.row_figures))
    assert named["Revenue"] == RowFigure("line_item", "revenue")
    assert named["Revenue growth against the prior year"] == RowFigure("metric", "revenue_growth_pct")
    assert named["General and administrative"] == RowFigure("line_item", "general_admin")
    assert "Research and development" not in named


MOVED = YearEndChange(2023, date(2023, 12, 31), 2025, date(2024, 4, 1), date(2025, 3, 31))


def moved_company(values):
    return CompanyData("ACME", "Acme Corp", list(values), [], {}, year_end_changes=(MOVED,))


@pytest.mark.parametrize("build", [income_statement, cash_flow, growth])
def test_an_annual_table_names_the_change_of_year_end(build):
    assert MOVED.sentence in build(moved_company([fy("revenue", 2023, MILLION), fy("revenue", 2025, MILLION)])).notes


def test_quarterly_results_name_the_change_only_while_they_span_it():
    def ended(year, number, end):
        return LineItemValue("revenue", "Q", year, number, end, MILLION, "resolved", None, "")

    before, first, second = (ended(2023, 4, date(2023, 12, 31)), ended(2025, 1, date(2024, 6, 30)),
                             ended(2025, 2, date(2024, 9, 30)))

    assert MOVED.sentence in quarterly_results(moved_company([before, first])).notes
    assert MOVED.sentence not in quarterly_results(moved_company([first, second])).notes


def test_a_quarter_is_set_beside_the_one_that_ended_a_year_earlier_whatever_its_number():
    def ended(year, number, end, value):
        return LineItemValue("revenue", "Q", year, number, end, value * MILLION, "resolved", None, "")

    table = quarter_results(moved_company([
        ended(2023, 2, date(2023, 6, 30), 10), ended(2025, 1, date(2024, 6, 30), 12)]), "FY2025Q1")

    assert [heading.partition(",")[0] for heading in table.columns[1:]] == ["FY2025 Q1", "FY2023 Q2"]
    assert texts(table)[0][1:] == ["12", "10"]


def test_a_quarter_with_none_a_year_earlier_stands_beside_an_empty_column():
    def ended(year, number, end, value):
        return LineItemValue("revenue", "Q", year, number, end, value * MILLION, "resolved", None, "")

    table = quarter_results(moved_company([
        ended(2024, 3, date(2024, 3, 29), 10), ended(2025, 3, date(2025, 10, 2), 12)]), "FY2025Q3")

    assert table.columns[1:] == ("FY2025 Q3, ended 2 Oct 2025", "A year earlier")
    assert texts(table)[0][1:] == ["12", "—"]
    assert "No quarter ended a year before FY2025 Q3, because the company's quarters moved." in table.notes

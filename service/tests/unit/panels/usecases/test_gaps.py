from solidus.kernel.facade import MetricValue
from solidus.panels.ports.facade import FigureName
from solidus.panels.usecases.gaps import gap_line, gap_notes
from support.panel_figures import annual, data_of, formula, panel, quarterly, series, store

NO_SOURCE = "no source found"
OPERATING_INCOME = {"line_item": "operating_income", "label": "Operating income", "problem": NO_SOURCE,
                    "fiscal_years": [2020, 2021, 2022, 2024]}
DEBT_REPAID = {"line_item": "debt_repaid", "label": "Debt repaid",
               "problem": "differs from the filed statement", "fiscal_years": [2020]}
GAPS = (OPERATING_INCOME, DEBT_REPAID)


def metric(name: str, year: int, *inputs: str) -> MetricValue:
    return MetricValue(name, "FY", year, None, None, inputs)


def lined(*names: str, gaps=GAPS, metrics=()) -> str | None:
    return gap_line(gap_notes([FigureName(*name.split(":")) for name in names], gaps, metrics))


def test_a_gap_names_the_line_item_its_problem_and_its_years():
    assert lined("line_item:operating_income") == (
        "Operating income: no source found in FY2020 to FY2022 and FY2024.")
    assert lined("line_item:debt_repaid", "line_item:operating_income") == (
        "Operating income: no source found in FY2020 to FY2022 and FY2024; "
        "Debt repaid: differs from the filed statement in FY2020.")


def test_a_metric_has_the_gaps_of_its_inputs_in_the_years_it_uses_them():
    metrics = (metric("operating_margin_pct", 2022, "operating_income", "revenue"),
               metric("operating_margin_pct", 2024, "revenue", "cost_of_revenue"))

    assert lined("metric:operating_margin_pct", metrics=metrics) == "Operating income: no source found in FY2022."


def test_a_metric_over_a_metric_has_the_gaps_of_the_line_items_below():
    metrics = (metric("fcf_growth_pct", 2020, "fcf"), metric("fcf", 2020, "cfo", "capex"))
    capex = {"line_item": "capex", "label": "Capital expenditures", "problem": "no source found; differs",
             "fiscal_years": [2020]}

    assert lined("metric:fcf_growth_pct", gaps=[capex], metrics=metrics) == (
        "Capital expenditures: no source found or differs in FY2020.")


def test_figures_without_a_gap_have_no_line():
    assert lined("line_item:revenue", "breakdown:segments/*", "kpi:operating_income") is None
    assert lined("line_item:operating_income", gaps=()) is None


def test_a_long_list_names_three_and_counts_the_rest():
    gaps = [{"line_item": name, "label": name.title(), "problem": NO_SOURCE, "fiscal_years": [2026]}
            for name in ("cash", "goodwill", "inventory", "receivables", "capex")]
    names = [f"line_item:{gap['line_item']}" for gap in gaps]

    assert lined(*names, gaps=gaps).endswith("Inventory: no source found in FY2026; 2 more line items.")
    assert lined(*names, gaps=gaps[:4]).endswith("; 1 more line item.")


def test_a_panel_answers_its_annual_gaps_and_none_for_quarters(storage):
    store(storage, annual("operating_income", {2024: None}, "unmapped"), quarterly("operating_income", {(2026, 1): 5.0}))
    shown = panel("line", series("operating_income"))

    assert data_of(storage, shown, gaps=GAPS)["gap"].startswith("Operating income: ")
    assert data_of(storage, shown, gaps=GAPS, period_type="Q")["gap"] is None
    assert data_of(storage, panel("line", series("operating_income", period_type="Q")), gaps=GAPS)["gap"] is None
    assert data_of(storage, panel("line", formula("debt_repaid * 2", "debt_repaid")), gaps=GAPS)["gap"] == (
        "Debt repaid: differs from the filed statement in FY2020.")


def test_an_annual_table_answers_the_gaps_of_its_rows(storage):
    table = {"name": "built", "columns": [""], "rows": [
        {"figure": {"source": "line_item", "name": "debt_repaid"}, "cells": [{"text": "Debt repaid"}]},
        {"figure": None, "cells": [{"text": "Operating income"}]}]}

    def gap_of(**description) -> str | None:
        return data_of(storage, panel("built_table", **description), gaps=GAPS, table_data=lambda *_: table)["gap"]

    assert gap_of(table="cash_spent") == "Debt repaid: differs from the filed statement in FY2020."
    assert gap_of(table="quarterly_results") is None


def test_a_note_names_the_years_it_concerns_and_one_about_years_not_answered_is_left_out(storage):
    store(storage, annual("operating_income", {2020: None, 2025: 1.0, 2026: 2.0}, "unmapped"))
    shown = panel("line", series("operating_income"))
    old = {**DEBT_REPAID, "line_item": "operating_income", "label": "Operating income"}

    every = data_of(storage, shown, gaps=[old])
    latest = data_of(storage, shown, gaps=[old], limit=2)

    assert every["gap_notes"] == [
        {"text": "Operating income: differs from the filed statement in FY2020.", "fiscal_years": [2020],
         "kind": "line_item"}]
    assert (latest["gap"], latest["gap_notes"]) == (None, [])

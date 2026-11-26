from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta

import pytest

from research_data.domain.records import PROJECTED_YEARS, Filing, Split
from research_data.usecases.projections import compute_projections

ASSUMPTIONS = {
    "revenue_growth_pct_year1": 10.0, "revenue_growth_pct_year5": 6.0,
    "net_margin_pct_year1": 12.0, "net_margin_pct_year5": 14.0,
    "fcf_margin_pct_year1": 10.0, "fcf_margin_pct_year5": 12.0,
    "share_count_change_pct": -1.0, "dividend_per_share_year1": 0.5, "dividend_growth_pct": 5.0,
    "pe_year5": 20.0,
}


def _compute(context, *, case="base", stage="proposed", assumptions=ASSUMPTIONS):
    return compute_projections(context, subject="MINI", case=case, stage=stage, assumptions=assumptions)


def _stored(context):
    with closing(context.read_store("MINI")) as store:
        return store.projection_cases("MINI")


def _annual(rows, name):
    annual = [row for row in rows if row.period_type == "FY" and (getattr(row, "line_item", None) or row.metric) == name]
    return max(annual, key=lambda row: row.fiscal_year)


def _base_figure(context, name):
    with closing(context.read_store("MINI")) as store:
        rows = store.line_item_values("MINI") if name in ("revenue", "diluted_shares") else store.metrics("MINI")
    return _annual(rows, name)


def test_a_sound_case_is_computed_and_stored(projectable_mini):
    answer = _compute(projectable_mini)

    stored = _stored(projectable_mini)
    assert answer.accepted and answer.reasons == []
    assert [(case.case, case.stage, len(case.years)) for case in stored] == [("base", "proposed", PROJECTED_YEARS)]


def test_the_answer_states_the_base_the_price_and_year_five(projectable_mini):
    answer = _compute(projectable_mini).to_dict()

    case = _stored(projectable_mini)[0]
    year_five = case.years[-1]
    assert answer == {
        "accepted": True, "reasons": [], "case": "base", "stage": "proposed",
        "base_fiscal_year": case.base.year.fiscal_year, "price": 100.0, "price_as_of": "2026-11-18",
        "year_five": {"revenue": year_five.revenue, "eps": year_five.eps,
                      "share_price": case.share_price_year5, "yearly_return_pct": case.yearly_return_pct},
    }


def test_the_base_year_carries_the_reported_figures(projectable_mini):
    _compute(projectable_mini)

    base = _stored(projectable_mini)[0].base
    revenue = _base_figure(projectable_mini, "revenue")
    assert base.year.fiscal_year == revenue.fiscal_year
    assert base.year.revenue == revenue.value
    assert base.year.diluted_shares == _base_figure(projectable_mini, "diluted_shares").value
    assert base.year.eps == _base_figure(projectable_mini, "eps").value
    assert base.year.dividend_per_share is None
    assert (base.price, base.price_as_of) == (100.0, date(2026, 11, 18))


def test_settling_a_case_replaces_its_proposal(projectable_mini):
    _compute(projectable_mini, stage="proposed")
    _compute(projectable_mini, stage="settled")

    assert [(case.case, case.stage) for case in _stored(projectable_mini)] == [("base", "settled")]


def test_unsound_assumptions_store_nothing(priced_mini):
    answer = _compute(priced_mini, assumptions={**ASSUMPTIONS, "pe_year5": -1.0, "dividend_growth_pct": "high"})

    assert not answer.accepted
    assert answer.reasons == ["dividend_growth_pct must be a number", "pe_year5 must be above 0 and at most 1000"]
    assert _stored(priced_mini) == []


def test_an_unknown_case_or_stage_is_refused(priced_mini):
    answer = _compute(priced_mini, case="rosy", stage="final", assumptions={})

    assert answer.reasons[:2] == ["rosy is not a case; use one of bull, base, bear",
                                  "final is not a stage; use one of proposed, settled"]
    assert len(answer.reasons) > 2
    assert answer.to_dict()["case"] == "rosy" and answer.to_dict()["stage"] == "final"
    assert _stored(priced_mini) == []


def test_a_refusal_carries_nothing_computed(priced_mini):
    answer = _compute(priced_mini, case="rosy").to_dict()

    assert answer["accepted"] is False
    assert (answer["base_fiscal_year"], answer["price"], answer["price_as_of"], answer["year_five"]) == (
        None, None, None, None)


def test_a_company_without_a_price_is_refused_with_the_fix(collected_mini):
    answer = _compute(collected_mini)

    assert answer.reasons == ["MINI has no closing price; collect it with collect_price"]
    assert _stored(collected_mini) == []


def test_an_unresolved_base_revenue_is_refused(projectable_mini):
    revenue = _base_figure(projectable_mini, "revenue")
    with closing(projectable_mini.store("MINI")) as store:
        values = store.line_item_values("MINI")
        store.replace_values("MINI", [
            replace(row, value=None, status="unmapped") if row == revenue else row for row in values])

    answer = _compute(projectable_mini)

    assert answer.reasons == [f"MINI's revenue for FY{revenue.fiscal_year} is not resolved"]
    assert _stored(projectable_mini) == []


def test_both_unresolved_base_figures_are_named(priced_mini):
    unresolved = [_base_figure(priced_mini, name) for name in ("revenue", "diluted_shares")]
    with closing(priced_mini.store("MINI")) as store:
        values = store.line_item_values("MINI")
        store.replace_values("MINI", [
            replace(row, value=None, status="unmapped") if row in unresolved else row for row in values])

    answer = _compute(priced_mini)

    year = unresolved[0].fiscal_year
    assert answer.reasons == [f"MINI's revenue for FY{year} is not resolved",
                              f"MINI's diluted share count for FY{year} is not resolved"]


def test_a_company_never_collected_is_refused(context_mini):
    answer = _compute(context_mini)

    assert answer.reasons == ["MINI has not been collected"]


def test_an_invalid_ticker_is_refused_with_its_own_message(context_mini):
    answer = compute_projections(context_mini, subject="not a ticker!", case="base", stage="proposed",
                                 assumptions=ASSUMPTIONS)

    assert not answer.accepted and len(answer.reasons) == 1


def test_a_later_price_does_not_move_a_stored_case(projectable_mini):
    _compute(projectable_mini)
    with closing(projectable_mini.store("MINI")) as store:
        store.set_price("MINI", date(2026, 11, 19), 250.0, "fake")

    assert _stored(projectable_mini)[0].base.price == 100.0


def _change_base_figure(context, name, **changes):
    row = _base_figure(context, name)
    with closing(context.store("MINI")) as store:
        values = store.line_item_values("MINI")
        store.replace_values("MINI", [replace(each, **changes) if each == row else each for each in values])
    return row


def _split(context, day):
    with closing(context.store("MINI")) as store:
        store.replace_splits("MINI", [Split(day, 2.0)])


@pytest.mark.parametrize("name, noun", [("revenue", "revenue"), ("diluted_shares", "diluted share count")])
@pytest.mark.parametrize("amount", [0.0, -5.0])
def test_a_base_that_is_not_above_zero_is_refused(projectable_mini, name, noun, amount):
    row = _change_base_figure(projectable_mini, name, value=amount)

    answer = _compute(projectable_mini)

    assert answer.reasons == [f"MINI's {noun} for FY{row.fiscal_year} is not above zero"]
    assert _stored(projectable_mini) == []


def _file_annual_report(context, *, days_after_year_end, form="10-K"):
    year_end = _base_figure(context, "diluted_shares").period_end
    filed = year_end + timedelta(days=days_after_year_end)
    with closing(context.store("MINI")) as store:
        store.replace_filings("MINI", [Filing("acc-base", form, filed, year_end, "report.htm", "")])
    return year_end, filed


def test_a_share_count_from_before_a_later_split_is_refused(projectable_mini):
    row = _base_figure(projectable_mini, "diluted_shares")
    _, filed = _file_annual_report(projectable_mini, days_after_year_end=40)
    split_day = filed + timedelta(days=1)
    _split(projectable_mini, split_day)

    answer = _compute(projectable_mini)

    assert answer.reasons == [f"MINI's share count for FY{row.fiscal_year} is from before the share split of "
                              f"{split_day.isoformat()}; collect again after the next quarterly filing"]
    assert _stored(projectable_mini) == []


def test_a_split_between_the_year_end_and_the_annual_report_is_accepted(projectable_mini):
    year_end, filed = _file_annual_report(projectable_mini, days_after_year_end=40)
    _split(projectable_mini, filed - timedelta(days=1))

    assert _compute(projectable_mini).accepted


def test_a_split_on_the_filing_date_is_accepted(projectable_mini):
    _, filed = _file_annual_report(projectable_mini, days_after_year_end=40)
    _split(projectable_mini, filed)

    assert _compute(projectable_mini).accepted


def test_an_amended_annual_report_does_not_move_the_cutoff_later(projectable_mini):
    year_end = _base_figure(projectable_mini, "diluted_shares").period_end
    original, amended = year_end + timedelta(days=40), year_end + timedelta(days=200)
    with closing(projectable_mini.store("MINI")) as store:
        store.replace_filings("MINI", [Filing("acc-a", "10-K/A", amended, year_end, "a.htm", ""),
                                       Filing("acc-o", "10-K", original, year_end, "o.htm", "")])
    _split(projectable_mini, original + timedelta(days=1))

    assert not _compute(projectable_mini).accepted


def test_without_an_annual_report_the_period_end_is_the_cutoff(projectable_mini):
    year_end = _base_figure(projectable_mini, "diluted_shares").period_end
    with closing(projectable_mini.store("MINI")) as store:
        store.replace_filings("MINI", [])
    _split(projectable_mini, year_end + timedelta(days=1))

    assert not _compute(projectable_mini).accepted


def test_a_split_on_or_before_the_base_period_end_is_accepted(projectable_mini):
    _file_annual_report(projectable_mini, days_after_year_end=40)
    _split(projectable_mini, _base_figure(projectable_mini, "diluted_shares").period_end)

    assert _compute(projectable_mini).accepted


def test_a_restated_share_count_is_accepted_after_a_later_split(projectable_mini):
    row = _change_base_figure(projectable_mini, "diluted_shares", detail="restated for a 2-for-1 split")
    _, filed = _file_annual_report(projectable_mini, days_after_year_end=40)
    _split(projectable_mini, filed + timedelta(days=30))

    assert _compute(projectable_mini).accepted

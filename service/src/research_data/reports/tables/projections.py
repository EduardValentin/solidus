from collections.abc import Sequence

from research_data.domain.records import PROJECTION_CASES, ProjectionCase, ProjectionYear
from research_data.reports.tables.company import date_text
from research_data.reports.tables.model import BuiltTable, Cell, figure_cell

CASE_USAGE = "projection_case needs a case: bull, base or bear"
ASSUMPTIONS_TITLE = "Projection assumptions (percentages, US dollars per share and a multiple)"
SUMMARY_TITLE = "What each case returns (US dollars per share, percentages and a multiple)"
STEPS_NOTE = "Between year one and year five, revenue growth and the two margins move in equal yearly steps."
PROPOSED_NOTE = "These assumptions are proposals; the owner has not settled them."

ASSUMPTION_ROWS = (
    ("Revenue growth in year one", "revenue_growth_pct_year1", "percent"),
    ("Revenue growth in year five", "revenue_growth_pct_year5", "percent"),
    ("Net margin in year one (net income as a share of revenue)", "net_margin_pct_year1", "percent"),
    ("Net margin in year five", "net_margin_pct_year5", "percent"),
    ("Free cash flow margin in year one (free cash flow as a share of revenue)", "fcf_margin_pct_year1", "percent"),
    ("Free cash flow margin in year five", "fcf_margin_pct_year5", "percent"),
    ("Yearly change in the diluted share count", "share_count_change_pct", "percent"),
    ("Dividend per share in year one", "dividend_per_share_year1", "USD per share"),
    ("Yearly growth of the dividend per share", "dividend_growth_pct", "percent"),
    ("Price-to-earnings multiple in year five", "pe_year5", "ratio"),
)

YEAR_ROWS = (
    ("Revenue", "revenue", "USD"),
    ("Revenue growth against the prior year", "revenue_growth_pct", "percent"),
    ("Net margin (net income as a share of revenue)", "net_margin_pct", "percent"),
    ("Net income", "net_income", "USD"),
    ("Free cash flow margin (free cash flow as a share of revenue)", "fcf_margin_pct", "percent"),
    ("Free cash flow", "fcf", "USD"),
    ("Diluted shares", "diluted_shares", "shares"),
    ("Earnings per diluted share", "eps", "USD per share"),
    ("Dividend per share", "dividend_per_share", "USD per share"),
)


def _by_case(cases: Sequence[ProjectionCase], subject: str) -> dict[str, ProjectionCase]:
    if not cases:
        raise ValueError(f"no projections are stored for {subject}; compute them with compute_projections")
    return {case.case: case for case in cases}


def _all_three(cases: Sequence[ProjectionCase], subject: str) -> list[ProjectionCase]:
    stored = _by_case(cases, subject)
    for name in PROJECTION_CASES:
        if name not in stored:
            raise ValueError(f"the {name} case is not stored")
    return [stored[name] for name in PROJECTION_CASES]


def _loss_note(case: ProjectionCase) -> str:
    return f"The {case.case} case ends year five with a loss, so it has no share price and no yearly return."


def _base_year_notes(ordered: Sequence[ProjectionCase]) -> tuple[str, ...]:
    if len({case.base.year.fiscal_year for case in ordered}) == 1:
        return ()
    return tuple(f"The {case.case} case starts from FY{case.base.year.fiscal_year}." for case in ordered)


def projection_assumptions(cases: Sequence[ProjectionCase], subject: str) -> BuiltTable:
    ordered = _all_three(cases, subject)
    rows = tuple(
        (Cell(label), *(figure_cell(getattr(case.assumptions, field), unit) for case in ordered))
        for label, field, unit in ASSUMPTION_ROWS)
    if all(case.stage == "settled" for case in ordered):
        latest = max(case.computed_at for case in ordered)
        settled = f"The owner settled these assumptions on {date_text(latest.date())}."
    else:
        settled = PROPOSED_NOTE
    return BuiltTable("projection_assumptions", ASSUMPTIONS_TITLE, ("", "Bull", "Base", "Bear"), rows,
                      (STEPS_NOTE, *_base_year_notes(ordered), settled))


def _year_cells(label: str, field: str, unit: str, years: Sequence[ProjectionYear]) -> tuple[Cell, ...]:
    return (Cell(label), *(figure_cell(getattr(year, field), unit) for year in years))


def projection_case(cases: Sequence[ProjectionCase], case: str, subject: str) -> BuiltTable:
    if case not in PROJECTION_CASES:
        raise ValueError(CASE_USAGE)
    stored = _by_case(cases, subject)
    if case not in stored:
        raise ValueError(f"the {case} case is not stored")
    chosen = stored[case]
    base_year = chosen.base.year.fiscal_year
    years = (chosen.base.year, *chosen.years)
    title = (f"{case.capitalize()} case, five years from FY{base_year} (millions of US dollars, except "
             "percentages, share counts and per-share amounts)")
    columns = ("", f"FY{base_year} (reported)", *(f"FY{year.fiscal_year}" for year in chosen.years))
    rows = tuple(_year_cells(label, field, unit, years) for label, field, unit in YEAR_ROWS)
    notes = (_loss_note(chosen),) if chosen.share_price_year5 is None else ()
    return BuiltTable("projection_case", title, columns, rows, notes)


def _above(higher: ProjectionCase, lower: ProjectionCase) -> bool:
    return (higher.share_price_year5 is not None and lower.share_price_year5 is not None
            and higher.share_price_year5 > lower.share_price_year5)


def _price_day_notes(ordered: Sequence[ProjectionCase]) -> tuple[str, ...]:
    days = {case.base.price_as_of for case in ordered}
    if len(days) == 1:
        return (f"The closing share price is that of {date_text(days.pop())}.",)
    return tuple(f"The closing share price of the {case.case} case is that of {date_text(case.base.price_as_of)}."
                 for case in ordered)


def projection_summary(cases: Sequence[ProjectionCase], subject: str) -> BuiltTable:
    bull, base, bear = ordered = _all_three(cases, subject)
    measures = (
        ("Earnings per diluted share in year five", [case.years[-1].eps for case in ordered], "USD per share"),
        ("Price-to-earnings multiple in year five", [case.assumptions.pe_year5 for case in ordered], "ratio"),
        ("Share price in year five (earnings per share times the multiple)",
         [case.share_price_year5 for case in ordered], "USD per share"),
        ("Dividends per share over the five years", [case.dividends_per_share_total for case in ordered],
         "USD per share"),
        ("Closing share price used", [case.base.price for case in ordered], "USD per share"),
        ("Yearly return over the five years, dividends included", [case.yearly_return_pct for case in ordered],
         "percent"),
    )
    rows = tuple((Cell(label), *(figure_cell(value, unit) for value in values)) for label, values, unit in measures)
    notes = [*_base_year_notes(ordered), *_price_day_notes(ordered), *(_loss_note(case) for case in ordered if case.share_price_year5 is None)]
    if _above(bear, base):
        notes.append("The bear case ends year five above the base case.")
    if _above(base, bull):
        notes.append("The base case ends year five above the bull case.")
    return BuiltTable("projection_summary", SUMMARY_TITLE, ("", "Bull", "Base", "Bear"), rows, tuple(notes))

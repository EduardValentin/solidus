from collections.abc import Collection, Sequence

from research_data.aggregate.tables.model import BuiltTable, Cell, figure_cell
from research_data.domain.records import BreakdownFigure


def revenue_breakdown(name: str, figures: Sequence[BreakdownFigure], stored_breakdowns: Collection[str]) -> BuiltTable:
    stored = [figure for figure in figures if figure.breakdown == name]
    if not stored and name in stored_breakdowns:
        raise ValueError(f"the {name} breakdown is stored but does not add up in any year; read the checks table")
    if not stored:
        raise ValueError(f"no breakdown named {name} is stored")
    years = sorted({figure.fiscal_year for figure in stored})
    by_member: dict[str, dict[int, BreakdownFigure]] = {}
    for figure in sorted(stored, key=lambda f: (f.position, f.fiscal_year)):
        by_member.setdefault(figure.member, {})[figure.fiscal_year] = figure

    rows = []
    for member, by_year in by_member.items():
        found = [by_year.get(year) for year in years]
        rows += [
            (Cell(member), *(figure_cell(f.value if f else None, "USD") for f in found)),
            (Cell(f"{member}, share of total revenue"),
             *(figure_cell(f.share_pct if f else None, "percent") for f in found)),
            (Cell(f"{member}, growth against the prior year"),
             *(figure_cell(f.growth_pct if f else None, "percent") for f in found)),
        ]
    singular = name.removesuffix("s")
    return BuiltTable(f"revenue_by_{singular}", f"Revenue by {singular} (millions of US dollars and percentages)",
                      ("", *(f"FY{year}" for year in years)), tuple(rows))

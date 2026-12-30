from collections.abc import Sequence
from datetime import UTC, datetime

from solidus.figures.facade import case_order_warnings, names, parse
from solidus.kernel.facade import (
    DERIVED_FIGURES,
    FigureAddress,
    LINE_ITEM_NAMES,
    LineItemValue,
    PROJECTION_CASES,
    ProjectionNode,
    StoredProjection,
)
from solidus.projections.usecases.base_year import projected_years
from solidus.projections.usecases.derived_figures import DERIVED_LABELS


def projection_answer(projection: StoredProjection) -> dict:
    tree = projection.tree
    return {
        "company": tree.company,
        "base_fiscal_year": tree.base_fiscal_year,
        "fiscal_years": list(projected_years(tree.base_fiscal_year)),
        "state": state(projection),
        "settled_at": moment(projection.settled_at),
        "changed_at": moment(projection.changed_at),
        "price": projection.price,
        "price_as_of": None if projection.price_as_of is None else projection.price_as_of.isoformat(),
        "lens": projection.lens,
        "rationale": projection.rationale,
        "nodes": [_node_answer(node, projection.basis.get(node.name)) for node in tree.nodes],
        "derived": [{"name": name, "label": DERIVED_LABELS[name], "unit": unit}
                    for name, unit in DERIVED_FIGURES.items()],
        "base_year": dict(projection.base_year),
        "cases": [_case_answer(projection, case) for case in PROJECTION_CASES],
        "warnings": case_order_warnings(projection.results),
    }


def address_answer(address: FigureAddress) -> dict:
    return {"source": address.source, "name": address.name, "period_type": address.period_type}


def state(projection: StoredProjection) -> str:
    if projection.settled_at is None:
        return "proposed"
    return "changed_since_settled" if projection.changed_at > projection.settled_at else "settled"


def moment(at: datetime | None) -> str | None:
    return None if at is None else at.astimezone(UTC).isoformat()


def _node_answer(node: ProjectionNode, basis: str | None) -> dict:
    return {
        "name": node.name,
        "label": node.label,
        "unit": node.unit,
        "kind": "assumption" if node.formula is None else "computed",
        "formula": node.formula,
        "inputs": [] if node.formula is None else list(names(parse(node.formula))),
        "better": node.better,
        "reported": None if node.reported is None else address_answer(node.reported),
        "base_value": node.base_value,
        "basis": basis,
    }


def _case_answer(projection: StoredProjection, case: str) -> dict:
    result = projection.results.get(case)
    if result is None:
        return {"case": case, "valued": False, "values": {}, "years": [], "share_price": None,
                "yearly_return_pct": None, "dividends_per_share_total": None}
    return {
        "case": case,
        "valued": True,
        "values": {name: list(values) for name, values in projection.values[case].values.items()},
        "years": [{"fiscal_year": year.fiscal_year, "figures": dict(year.figures)} for year in result.years],
        "share_price": result.share_price,
        "yearly_return_pct": result.yearly_return_pct,
        "dividends_per_share_total": result.dividends_per_share_total,
    }


def projection_brief(projection: StoredProjection, rows: Sequence[LineItemValue]) -> str:
    tree = projection.tree
    cases = [f"{case} {result.yearly_return_pct}%" for case, result in projection.results.items()
             if result.yearly_return_pct is not None]
    reported = {row.line_item: row.value for row in rows
                if row.period_type == "FY" and row.fiscal_year == tree.base_fiscal_year
                and row.status == "resolved" and row.value is not None}
    statements = [f"{LINE_ITEM_NAMES[key]} {reported[key]}" for key in
                  ("revenue", "gross_profit", "operating_income", "net_income", "cfo", "capex", "cash", "long_term_debt")
                  if key in reported]
    anchors = [f"{node.label} {projection.base_year[node.name]} {node.unit}" for node in tree.nodes
               if node.reported is not None and node.name in projection.base_year]
    return "\n".join([
        f"Projection: {state(projection)}, updated {moment(projection.changed_at)}, lens: {projection.lens or 'unset'}.",
        f"Stored base inputs FY{tree.base_fiscal_year}: " + (", ".join(anchors) or "none linked"),
        f"Financial statements FY{tree.base_fiscal_year} (USD): " + (", ".join(statements) or "unavailable"),
        "Annual returns: " + (", ".join(cases) or "unavailable"),
    ])

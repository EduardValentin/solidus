from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from solidus.figures.facade import project_tree
from solidus.kernel.facade import (
    CaseValues,
    FigureAddress,
    ProjectionNode,
    ProjectionTree,
    REQUIRED_NODES,
    StoredProjection,
)

ALFA = "ALFA"
BRAV = "BRAV"
BASE_FISCAL_YEAR = 2026
CHANGED_AT = datetime(2026, 12, 20, 9, 30, tzinfo=UTC)
LATER = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
PRICE = 50.0
PRICE_AS_OF = date(2026, 12, 19)
ALL_CASES = ("bull", "base", "bear")
ASSUMED = {
    "revenue": 1000.0, "gross_margin": 40.0, "operating_profit": 200.0, "net_income": 150.0,
    "free_cash_flow": 130.0, "diluted_shares": 100.0, "exit_multiple": 20.0, "dividend_per_share": 0.1,
}


def node(name, company=ALFA, **fields):
    return ProjectionNode(**{"name": name, "label": name.replace("_", " "), "unit": "USD", **fields})


def nodes_of(company=ALFA):
    return (
        node("revenue", reported=FigureAddress(company, "line_item", "revenue", "FY")),
        node("gross_margin", unit="percent", base_value=41.5),
        node("gross_profit", formula="revenue * gross_margin / 100"),
        *(node(name, better="lower" if name == "diluted_shares" else "higher")
          for name in REQUIRED_NODES if name not in ("revenue", "gross_profit")),
    )


def projection(company=ALFA, *, cases=("base",), nodes=None, changed_at=CHANGED_AT, **assumed):
    tree = ProjectionTree(company, BASE_FISCAL_YEAR, nodes or nodes_of(company))
    given = {**ASSUMED, **assumed}
    values = {
        case: CaseValues(case, {
            each.name: tuple(given[each.name] + year for year in range(5))
            for each in tree.nodes if each.formula is None
        })
        for case in cases
    }
    base = {"revenue": 900.0, "gross_margin": 41.5} if cases else {}
    results = {case: project_tree(tree, values[case], base, PRICE) for case in cases}
    return StoredProjection(tree, values, base, results, PRICE, PRICE_AS_OF, changed_at, None, None, None, {})


def save(store, saved):
    with store.writing(saved.tree.company) as writer:
        writer.replace(saved)


class Interrupted(Exception):
    pass


def test_a_company_without_a_projection_has_none(store):
    assert store.stored(ALFA) is None
    assert store.every_stored() == []
    with store.writing(ALFA) as writer:
        assert writer.stored() is None


def test_replacing_a_projection_leaves_one_version(store):
    save(store, projection())
    newer = projection(revenue=2000.0, changed_at=LATER)

    save(store, newer)

    assert store.stored(ALFA) == newer
    assert store.every_stored() == [newer]


def test_every_stored_projection_comes_by_company(store):
    save(store, projection(BRAV, cases=("bear",)))
    save(store, projection(ALFA))

    assert store.every_stored() == [projection(ALFA), projection(BRAV, cases=("bear",))]
    assert store.stored(BRAV) == projection(BRAV, cases=("bear",))


def test_values_and_years_are_written_together(store):
    first = projection(cases=ALL_CASES)
    save(store, first)

    with pytest.raises(Interrupted):
        with store.writing(ALFA) as writer:
            writer.replace(projection(revenue=2000.0, changed_at=LATER))
            assert writer.stored() == projection(revenue=2000.0, changed_at=LATER)
            raise Interrupted

    assert store.stored(ALFA) == first


def test_a_case_that_ends_with_a_loss_keeps_no_share_price(store):
    saved = projection(net_income=-500.0)

    save(store, saved)

    result = store.stored(ALFA).results["base"]
    assert (result.share_price, result.yearly_return_pct) == (None, None)
    assert store.stored(ALFA) == saved


def test_a_projection_with_no_valued_case_keeps_no_base_year(store):
    unvalued = projection(cases=())

    save(store, replace(unvalued, base_year={"revenue": 900.0}, price=None, price_as_of=None))

    assert store.stored(ALFA) == replace(unvalued, price=None, price_as_of=None)


def test_a_node_keeps_the_figure_it_is_tracked_against(store):
    save(store, projection())

    kept = {each.name: each for each in store.stored(ALFA).tree.nodes}

    assert kept["revenue"].reported == FigureAddress(ALFA, "line_item", "revenue", "FY")
    assert (kept["gross_margin"].reported, kept["gross_margin"].base_value) == (None, 41.5)
    assert kept["diluted_shares"].better == "lower"
    assert store.stored(ALFA).tree == projection().tree


def test_settling_stamps_the_date(store):
    save(store, projection())

    with store.writing(ALFA) as writer:
        writer.mark_settled(LATER)

    assert store.stored(ALFA) == replace(projection(), settled_at=LATER)


def test_removing_a_node_removes_its_values(store):
    nodes = (*nodes_of(), node("capital_spending"))
    save(store, projection(nodes=nodes, capital_spending=70.0))

    save(store, projection())

    kept = store.stored(ALFA)
    assert "capital_spending" not in [each.name for each in kept.tree.nodes]
    assert "capital_spending" not in kept.values["base"].values
    assert all("capital_spending" not in year.figures for year in kept.results["base"].years)


def reasoned(**fields):
    basis = {"revenue": "Stores open every year.", "gross_margin": "Freight has eased."}
    return replace(projection(**fields), lens="value", rationale="Sales grow.\n\nMargins hold.", basis=basis)


def test_the_reasoning_is_kept_across_a_replace(store):
    save(store, reasoned())
    newer = reasoned(revenue=2000.0, changed_at=LATER)

    save(store, newer)

    assert store.stored(ALFA) == newer
    assert store.every_stored() == [newer]


def test_a_removed_node_loses_its_basis(store):
    nodes = (*nodes_of(), node("capital_spending"))
    kept = reasoned()
    save(store, replace(reasoned(nodes=nodes, capital_spending=70.0),
                        basis={**kept.basis, "capital_spending": "Two plants."}))

    save(store, replace(kept, basis={**kept.basis, "capital_spending": "Two plants."}))

    assert store.stored(ALFA).basis == kept.basis

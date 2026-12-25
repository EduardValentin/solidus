import pytest

from fakes import InMemoryProjectionStore, InMemoryStorage
from port_contracts.projection_store import ALFA, projection, save
from solidus.figure_addresses.usecases.facade import FigureService
from solidus.kernel.facade import Company, DERIVED_FIGURES, FigureAddress
from solidus.projections.usecases.facade import ProjectionFigureSource

PROJECTED_YEARS = [2027, 2028, 2029, 2030, 2031]


@pytest.fixture
def store():
    return InMemoryProjectionStore()


@pytest.fixture
def figures(store):
    storage = InMemoryStorage()
    storage.open().register_company(Company(ALFA, "0000000001", "Alfa Corp", "1231"))
    return FigureService(storage, lambda reader: (ProjectionFigureSource(store),))


def resolved(figures, name, period_type="FY"):
    return figures.resolve_figure(company=ALFA, source="projection", name=name, period_type=period_type)


def test_a_projection_figure_resolves_with_status_projected(store, figures):
    save(store, projection(cases=("base",)))

    answer = resolved(figures, "base/revenue")

    assert (answer["label"], answer["unit"]) == ("revenue (base case)", "USD")
    assert [point["fiscal_year"] for point in answer["points"]] == PROJECTED_YEARS
    assert [point["value"] for point in answer["points"]] == [1000.0, 1001.0, 1002.0, 1003.0, 1004.0]
    assert {(point["status"], point["fiscal_quarter"], point["period_end"]) for point in answer["points"]} == {
        ("projected", None, None)}


def test_every_node_and_derived_figure_of_a_valued_case_is_listed(store, figures):
    saved = projection(cases=("bull", "base"))
    save(store, saved)

    listed = {entry["address"]["name"]: (entry["label"], entry["unit"], entry["address"]["period_type"])
              for entry in figures.list_figures(ticker=ALFA)}

    node_names = [node.name for node in saved.tree.nodes]
    assert set(listed) == {f"{case}/{name}" for case in ("bull", "base") for name in (*node_names, *DERIVED_FIGURES)}
    assert listed["bull/gross_margin"] == ("gross margin (bull case)", "percent", "FY")
    assert listed["base/eps"] == ("Diluted earnings per share (base case)", "USD per share", "FY")


@pytest.mark.parametrize(("name", "period_type"), [
    ("bear/revenue", "FY"), ("base/revenue", "Q"), ("base/share_price", "FY"), ("base/yearly_return_pct", "FY"),
    ("revenue", "FY"),
])
def test_a_case_without_values_has_no_figures(store, figures, name, period_type):
    save(store, projection(cases=("base",)))

    assert figures.series(FigureAddress(ALFA, "projection", name, period_type)) is None


def test_a_company_without_a_projection_lists_no_figures(figures):
    assert figures.list_figures(ticker=ALFA) == []

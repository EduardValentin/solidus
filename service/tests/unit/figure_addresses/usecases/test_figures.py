import pytest

from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.figure_addresses.usecases.facade import addresses, resolve
from solidus.kernel.facade import FigureAddress, FigureSeries


class ListedFigureSource:
    def __init__(self, name: str, series: list[FigureSeries]) -> None:
        self.name = name
        self.held = series
        self.asked: list[FigureAddress] = []

    def series(self, address: FigureAddress) -> FigureSeries | None:
        self.asked.append(address)
        return next((each for each in self.held if each.address == address), None)

    def addresses(self, company: str) -> list[FigureSeries]:
        return list(self.held)


def figure(source: str, name: str, period_type: str = "FY", label: str = "") -> FigureSeries:
    return FigureSeries(FigureAddress("MINI", source, name, period_type), label or name, "USD", ())


def test_a_new_source_needs_no_change_to_resolve():
    line_item = ListedFigureSource("line_item", [figure("line_item", "revenue")])
    mood = ListedFigureSource("mood", [figure("mood", "cheer")])
    sources = [line_item, mood]

    assert resolve(sources, FigureAddress("MINI", "mood", "cheer", "FY")) == mood.held[0]
    assert [each.address.name for each in addresses(sources, "MINI")] == ["revenue", "cheer"]
    with pytest.raises(UnknownFigure, match="^kpi is not a figure source; use one of line_item, mood$"):
        resolve(sources, FigureAddress("MINI", "kpi", "cheer", "FY"))


@pytest.mark.parametrize("case, address, message", [
    ("source", FigureAddress("MINI", "kpi", "revenue", "FY"),
     "kpi is not a figure source; use one of line_item"),
    ("name", FigureAddress("MINI", "line_item", "revenu", "FY"),
     "MINI has no line_item figure named revenu with period type FY"),
])
def test_an_unknown_figure_names_what_is_missing(case, address, message):
    sources = [ListedFigureSource("line_item", [figure("line_item", "revenue")])]
    with pytest.raises(UnknownFigure) as refused:
        resolve(sources, address)
    assert str(refused.value) == message


def test_a_name_with_another_period_type_only_is_refused_as_a_name():
    sources = [ListedFigureSource("metric", [figure("metric", "roic_pct", "FY")])]
    with pytest.raises(UnknownFigure, match="^MINI has no metric figure named roic_pct with period type TTM$"):
        resolve(sources, FigureAddress("MINI", "metric", "roic_pct", "TTM"))


def test_addresses_come_by_source_then_name_then_period_type():
    first = ListedFigureSource("line_item", [
        figure("line_item", "revenue", "TTM"),
        figure("line_item", "revenue", "Q"),
        figure("line_item", "revenue", "FY"),
        figure("line_item", "capex", "FY"),
    ])
    second = ListedFigureSource("metric", [figure("metric", "alpha", "FY")])

    found = [(each.address.source, each.address.name, each.address.period_type)
             for each in addresses([first, second], "MINI")]

    assert found == [
        ("line_item", "capex", "FY"),
        ("line_item", "revenue", "FY"),
        ("line_item", "revenue", "Q"),
        ("line_item", "revenue", "TTM"),
        ("metric", "alpha", "FY"),
    ]


def test_the_source_is_refused_before_the_period_type():
    source = ListedFigureSource("line_item", [figure("line_item", "revenue")])

    with pytest.raises(UnknownFigure, match="^nonsense is not a figure source; use one of line_item$"):
        resolve([source], FigureAddress("MINI", "nonsense", "revenue", "M"))
    with pytest.raises(ValueError, match="^period_type must be one of FY, Q, TTM$"):
        resolve([source], FigureAddress("MINI", "line_item", "revenue", "M"))
    assert source.asked == []


def test_the_first_source_of_a_name_answers():
    metric = ListedFigureSource("metric", [figure("metric", "revenue", label="metric")])
    first = ListedFigureSource("line_item", [figure("line_item", "revenue", label="first")])
    second = ListedFigureSource("line_item", [figure("line_item", "revenue", label="second")])
    address = FigureAddress("MINI", "line_item", "revenue", "FY")

    answer = resolve([metric, first, second], address)

    assert answer.label == "first"
    assert first.asked == [address]
    assert metric.asked == []
    assert second.asked == []

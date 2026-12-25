from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, date, datetime
from typing import NamedTuple

import pytest

from fakes import InMemoryStorage
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.figure_addresses.usecases.facade import addresses, FigureService, resolve, store_figure_sources
from solidus.kernel.facade import (
    BreakdownFigure,
    Company,
    FigureAddress,
    FigurePoint,
    FigureSeries,
    InvalidTicker,
    LineItemValue,
    MetricValue,
    TextFigure,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
MINI = Company("MINI", "0000000002", "Mini Corp", "1231")
PEER = Company("PEER", "0000000003", "Peer Inc", "1231")
THE_FOUR = "line_item, metric, breakdown, text_figure"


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


def mini_address(source: str, name: str, period_type: str = "FY") -> FigureAddress:
    return FigureAddress("MINI", source, name, period_type)


def figure(address: FigureAddress, label: str = "") -> FigureSeries:
    return FigureSeries(address, label or address.name, "USD", ())


def test_a_new_source_needs_no_change_to_resolve():
    line_item = ListedFigureSource("line_item", [figure(mini_address("line_item", "revenue"))])
    mood = ListedFigureSource("mood", [figure(mini_address("mood", "cheer"))])
    sources = [line_item, mood]

    assert resolve(sources, FigureAddress("MINI", "mood", "cheer", "FY")) == mood.held[0]
    assert [each.address.name for each in addresses(sources, "MINI")] == ["revenue", "cheer"]
    with pytest.raises(UnknownFigure, match="^kpi is not a figure source; use one of line_item, mood$"):
        resolve(sources, FigureAddress("MINI", "kpi", "cheer", "FY"))


def resolve_among_listed(address: FigureAddress) -> FigureSeries:
    return resolve([ListedFigureSource("line_item", [figure(mini_address("line_item", "revenue"))])], address)


UNKNOWN_FIGURES = {
    "source": (
        lambda storage: resolve_among_listed(FigureAddress("MINI", "kpi", "revenue", "FY")),
        "kpi is not a figure source; use one of line_item"),
    "name": (
        lambda storage: resolve_among_listed(FigureAddress("MINI", "line_item", "revenu", "FY")),
        "MINI has no line_item figure named revenu with period type FY"),
    "company": (
        lambda storage: service_over(storage).resolve_figure(
            company="ZZZZ", source="line_item", name="revenue", period_type="FY"),
        "ZZZZ is not loaded"),
}


@pytest.mark.parametrize("case", sorted(UNKNOWN_FIGURES))
def test_an_unknown_figure_names_what_is_missing(storage, case):
    attempt, message = UNKNOWN_FIGURES[case]
    with pytest.raises(UnknownFigure) as refused:
        attempt(storage)
    assert str(refused.value) == message


def test_a_name_with_another_period_type_only_is_refused_as_a_name():
    sources = [ListedFigureSource("metric", [figure(mini_address("metric", "roic_pct", "FY"))])]
    with pytest.raises(UnknownFigure, match="^MINI has no metric figure named roic_pct with period type TTM$"):
        resolve(sources, FigureAddress("MINI", "metric", "roic_pct", "TTM"))


def test_addresses_come_by_source_then_name_then_period_type():
    first = ListedFigureSource("line_item", [
        figure(mini_address("line_item", "revenue", "TTM")),
        figure(mini_address("line_item", "revenue", "Q")),
        figure(mini_address("line_item", "revenue", "FY")),
        figure(mini_address("line_item", "capex", "FY")),
    ])
    second = ListedFigureSource("metric", [figure(mini_address("metric", "alpha", "FY"))])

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
    source = ListedFigureSource("line_item", [figure(mini_address("line_item", "revenue"))])

    with pytest.raises(UnknownFigure, match="^nonsense is not a figure source; use one of line_item$"):
        resolve([source], FigureAddress("MINI", "nonsense", "revenue", "M"))
    with pytest.raises(ValueError, match="^period_type must be one of FY, Q, TTM$"):
        resolve([source], FigureAddress("MINI", "line_item", "revenue", "M"))
    assert source.asked == []


def test_the_first_source_of_a_name_answers():
    metric = ListedFigureSource("metric", [figure(mini_address("metric", "revenue"), label="metric")])
    first = ListedFigureSource("line_item", [figure(mini_address("line_item", "revenue"), label="first")])
    second = ListedFigureSource("line_item", [figure(mini_address("line_item", "revenue"), label="second")])
    address = FigureAddress("MINI", "line_item", "revenue", "FY")

    answer = resolve([metric, first, second], address)

    assert answer.label == "first"
    assert first.asked == [address]
    assert metric.asked == []
    assert second.asked == []


def year_end(year: int) -> date:
    return date(year, 12, 31)


def quarter_end(year: int, quarter: int) -> date:
    return date(year, 3 * quarter, 30)


class ValueWithStatus(NamedTuple):
    value: float | None = 100.0
    status: str = "resolved"


class FiscalPeriod(NamedTuple):
    period_type: str
    fiscal_year: int
    fiscal_quarter: int


class MemberOf(NamedTuple):
    breakdown: str
    name: str


class Quantity(NamedTuple):
    value: float = 7.5
    unit: str = "USD"


def line_item(name: str, year: int, reported: ValueWithStatus = ValueWithStatus()) -> LineItemValue:
    return LineItemValue(name, "FY", year, None, year_end(year), reported.value, reported.status, None, "")


def quarterly(name: str, period: FiscalPeriod, value: float = 25.0) -> LineItemValue:
    return LineItemValue(name, period.period_type, period.fiscal_year, period.fiscal_quarter,
                         quarter_end(period.fiscal_year, period.fiscal_quarter), value, "resolved", None, "")


def metric(name: str, year: int, value: float | None = 40.0) -> MetricValue:
    return MetricValue(name, "FY", year, None, value, ())


def member(member_of: MemberOf, year: int, value: float | None = 60.0) -> BreakdownFigure:
    return BreakdownFigure(member_of.breakdown, member_of.name, 0, year, year_end(year), value, None, None)


def text_figure(name: str, period: str, quantity: Quantity = Quantity()) -> TextFigure:
    return TextFigure(name, period, quantity.value, quantity.unit, "MINI/press-release.md", None, "0" * 64)


def store_values(storage: InMemoryStorage, *values: LineItemValue) -> None:
    with closing(storage.open()) as store:
        store.replace_values("MINI", values)


def store_metrics(storage: InMemoryStorage, *metrics: MetricValue) -> None:
    with closing(storage.open()) as store:
        store.replace_metrics("MINI", metrics)


def store_members(storage: InMemoryStorage, *members: BreakdownFigure) -> None:
    with closing(storage.open()) as store:
        store.replace_breakdown_figures("MINI", members)


def record_text_figures(storage: InMemoryStorage, *figures: TextFigure, ticker: str = "MINI") -> None:
    with closing(storage.open()) as store:
        for each in figures:
            store.add_text_figure(ticker, each)


def store_one_of_each_source(storage: InMemoryStorage) -> None:
    store_values(storage, line_item("revenue", 2025, ValueWithStatus(900.0)), line_item("revenue", 2026, ValueWithStatus(1000.0)),
                 line_item("gross_profit", 2026, ValueWithStatus(400.0)))
    store_metrics(storage, metric("gross_margin_pct", 2026, 40.0))
    store_members(storage, member(MemberOf("segments", "North America"), 2026, 600.0))
    record_text_figures(storage, text_figure("severance_charges", "FY2026", Quantity(12.0)))


@pytest.fixture
def storage() -> InMemoryStorage:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.upsert_company(MINI, NOW)
    return storage


@contextmanager
def sources_over(storage) -> Iterator[tuple]:
    with closing(storage.open_read_only()) as reader, reader.transaction():
        yield store_figure_sources(reader)


def resolved(storage: InMemoryStorage, address: FigureAddress) -> FigureSeries:
    with sources_over(storage) as sources:
        return resolve(sources, address)


def listed(storage: InMemoryStorage) -> list[FigureSeries]:
    with sources_over(storage) as sources:
        return addresses(sources, "MINI")


def listed_names(storage: InMemoryStorage) -> list[tuple[str, str, str]]:
    return [(each.address.source, each.address.name, each.address.period_type) for each in listed(storage)]


def service_over(storage) -> FigureService:
    return FigureService(storage, store_figure_sources)


def test_a_series_is_read_by_its_address(storage):
    store_values(storage, line_item("revenue", 2025, ValueWithStatus(900.0)))

    found = service_over(storage).series(mini_address("line_item", "revenue"))

    assert [(point.fiscal_year, point.value) for point in found.points] == [(2025, 900.0)]


@pytest.mark.parametrize("address", [
    FigureAddress("ZZZZ", "line_item", "revenue", "FY"),
    FigureAddress("MINI", "kpi", "revenue", "FY"),
    FigureAddress("MINI", "line_item", "revenu", "FY"),
], ids=["company", "source", "name"])
def test_a_series_that_does_not_exist_is_none(storage, address):
    assert service_over(storage).series(address) is None


STORED_SERIES = {
    "line_item": (
        lambda storage: store_values(storage, line_item("revenue", 2025, ValueWithStatus(900.0)),
                                     line_item("revenue", 2026, ValueWithStatus(1000.0, "computed"))),
        FigureSeries(FigureAddress("MINI", "line_item", "revenue", "FY"), "Revenue", "USD", (
            FigurePoint(2025, None, date(2025, 12, 31), 900.0, "resolved"),
            FigurePoint(2026, None, date(2026, 12, 31), 1000.0, "computed"),
        ))),
    "metric": (
        lambda storage: (
            store_values(storage, line_item("revenue", 2025), line_item("revenue", 2026)),
            store_metrics(storage, metric("gross_margin_pct", 2025, 38.5), metric("gross_margin_pct", 2026, 41.0)),
        ),
        FigureSeries(FigureAddress("MINI", "metric", "gross_margin_pct", "FY"), "Gross margin", "percent", (
            FigurePoint(2025, None, date(2025, 12, 31), 38.5, "computed"),
            FigurePoint(2026, None, date(2026, 12, 31), 41.0, "computed"),
        ))),
    "breakdown": (
        lambda storage: store_members(storage, member(MemberOf("segments", "North America"), 2025, 550.0),
                                      member(MemberOf("segments", "North America"), 2026, 600.0),
                                      member(MemberOf("segments", "Europe"), 2026, 400.0)),
        FigureSeries(FigureAddress("MINI", "breakdown", "segments/North America", "FY"), "North America", "USD", (
            FigurePoint(2025, None, date(2025, 12, 31), 550.0, "resolved"),
            FigurePoint(2026, None, date(2026, 12, 31), 600.0, "resolved"),
        ))),
    "text_figure": (
        lambda storage: record_text_figures(storage, text_figure("severance_charges", "FY2026", Quantity(12.0))),
        FigureSeries(FigureAddress("MINI", "text_figure", "severance_charges", "FY"), "severance_charges", "USD", (
            FigurePoint(2026, None, None, 12.0, "resolved"),
        ))),
}


@pytest.mark.parametrize("source", sorted(STORED_SERIES))
def test_each_source_resolves_to_its_stored_values(storage, source):
    store, expected = STORED_SERIES[source]
    store(storage)

    found = resolved(storage, expected.address)

    assert found == expected


def test_a_line_not_reported_keeps_its_status(storage):
    store_values(storage, line_item("research_development", 2026, ValueWithStatus(None, "not_reported")))

    found = resolved(storage, mini_address("line_item", "research_development"))

    assert [(point.value, point.status) for point in found.points] == [(None, "not_reported")]


@pytest.mark.parametrize("period_type", ["Q", "TTM"])
def test_a_quarter_and_a_trailing_point_carry_their_quarter(storage, period_type):
    store_values(storage, line_item("revenue", 2026), quarterly("revenue", FiscalPeriod(period_type, 2026, 2), 260.0))

    found = resolved(storage, mini_address("line_item", "revenue", period_type))

    assert found.points == (FigurePoint(2026, 2, date(2026, 6, 30), 260.0, "resolved"),)


class ReaderInStoredOrder:
    def __init__(self, reader, values: list[LineItemValue]) -> None:
        self._reader = reader
        self._values = values

    def line_item_values(self, ticker: str) -> list[LineItemValue]:
        return list(self._values)

    def __getattr__(self, name: str):
        return getattr(self._reader, name)


def test_points_come_by_year_then_quarter(storage):
    out_of_order = [quarterly("revenue", FiscalPeriod("Q", 2026, 2)), quarterly("revenue", FiscalPeriod("Q", 2025, 4)),
                    quarterly("revenue", FiscalPeriod("Q", 2026, 1))]
    with closing(storage.open_read_only()) as reader, reader.transaction():
        sources = store_figure_sources(ReaderInStoredOrder(reader, out_of_order))

        found = resolve(sources, FigureAddress("MINI", "line_item", "revenue", "Q"))

    assert [(point.fiscal_year, point.fiscal_quarter) for point in found.points] == [(2025, 4), (2026, 1), (2026, 2)]


def test_a_label_drops_its_brackets(storage):
    store_values(storage, line_item("diluted_shares", 2026, ValueWithStatus(412.5)))

    found = resolved(storage, mini_address("line_item", "diluted_shares"))

    assert (found.label, found.unit, found.points[0].value) == ("Diluted shares", "shares", 412.5)


def test_a_metric_with_no_value_is_unmapped_and_empty(storage):
    store_metrics(storage, metric("gross_margin_pct", 2026, None))

    found = resolved(storage, mini_address("metric", "gross_margin_pct"))

    assert [(point.value, point.status) for point in found.points] == [(None, "unmapped")]


def test_a_breakdown_member_with_no_value_is_unmapped_and_empty(storage):
    store_members(storage, member(MemberOf("regions", "Asia"), 2026, None))

    found = resolved(storage, mini_address("breakdown", "regions/Asia"))

    assert [(point.value, point.status) for point in found.points] == [(None, "unmapped")]


def test_a_metric_name_without_a_label_is_labelled_by_itself(storage):
    store_metrics(storage, metric("made_up", 2026))

    found = resolved(storage, mini_address("metric", "made_up"))

    assert (found.label, found.unit) == ("made_up", "")


def test_a_metric_with_no_line_items_of_its_period_has_no_period_end(storage):
    store_metrics(storage, metric("gross_margin_pct", 2026))

    found = resolved(storage, mini_address("metric", "gross_margin_pct"))

    assert found.points[0].period_end is None


def test_a_breakdown_name_is_split_at_the_first_slash(storage):
    store_members(storage, member(MemberOf("channels", "Wholesale/Other, net"), 2026, 75.0))

    found = resolved(storage, mini_address("breakdown", "channels/Wholesale/Other, net"))

    assert (found.label, found.points[0].value) == ("Wholesale/Other, net", 75.0)
    with pytest.raises(UnknownFigure, match="^MINI has no breakdown figure named channels with period type FY$"):
        resolved(storage, mini_address("breakdown", "channels"))


def test_a_breakdown_has_annual_values_only(storage):
    store_members(storage, member(MemberOf("segments", "Europe"), 2026))

    with pytest.raises(UnknownFigure, match="^MINI has no breakdown figure named segments/Europe with period type Q$"):
        resolved(storage, mini_address("breakdown", "segments/Europe", "Q"))


def test_a_text_figure_recorded_for_a_quarter_resolves_with_its_quarter(storage):
    record_text_figures(storage, text_figure("guided_revenue", "FY2026 Q2", Quantity(3.2)))

    found = resolved(storage, mini_address("text_figure", "guided_revenue", "Q"))

    assert found.points == (FigurePoint(2026, 2, None, 3.2, "resolved"),)
    with pytest.raises(UnknownFigure, match="with period type FY$"):
        resolved(storage, mini_address("text_figure", "guided_revenue", "FY"))


@pytest.mark.parametrize("period", ["FY2026Q4", "Q4 FY2026", "fiscal 2026", "FY26", "FY2026 Q5", "FY2026  Q1"])
def test_a_text_figure_with_a_period_written_another_way_has_no_address(storage, period):
    record_text_figures(storage, text_figure("odd_charge", period), text_figure("severance_charges", "FY2026"))

    assert listed_names(storage) == [("text_figure", "severance_charges", "FY")]
    with pytest.raises(UnknownFigure, match="^MINI has no text_figure figure named odd_charge with period type FY$"):
        resolved(storage, mini_address("text_figure", "odd_charge", "FY"))
    with pytest.raises(UnknownFigure, match="^MINI has no text_figure figure named odd_charge with period type Q$"):
        resolved(storage, mini_address("text_figure", "odd_charge", "Q"))


def test_a_text_figure_of_another_company_is_not_returned(storage):
    record_text_figures(storage, text_figure("severance_charges", "FY2026"), ticker="PEER")

    assert listed(storage) == []
    with pytest.raises(UnknownFigure):
        resolved(storage, mini_address("text_figure", "severance_charges"))


def test_a_text_figure_series_takes_the_unit_of_its_latest_period(storage):
    record_text_figures(storage, text_figure("store_count_change", "FY2025", Quantity(12.0, "percent")),
                        text_figure("store_count_change", "FY2026", Quantity(5.0, "USD")))

    found = resolved(storage, mini_address("text_figure", "store_count_change"))

    assert (found.unit, found.points) == ("USD", (FigurePoint(2026, None, None, 5.0, "resolved"),))


def test_every_listed_address_resolves_with_a_point(storage):
    store_one_of_each_source(storage)
    with sources_over(storage) as sources:
        every = addresses(sources, "MINI")

        answers = [resolve(sources, each.address) for each in every]

    assert {each.address.source for each in every} == {"line_item", "metric", "breakdown", "text_figure"}
    assert all(each.points == () for each in every)
    assert [(each.label, each.unit) for each in answers] == [(each.label, each.unit) for each in every]
    assert all(each.points for each in answers)


def test_the_list_holds_addresses_labels_and_units_and_no_points(storage):
    store_one_of_each_source(storage)

    answer = service_over(storage).list_figures(ticker="MINI")

    assert answer == [
        {"address": {"company": "MINI", "source": "line_item", "name": "gross_profit", "period_type": "FY"},
         "label": "Gross profit", "unit": "USD"},
        {"address": {"company": "MINI", "source": "line_item", "name": "revenue", "period_type": "FY"},
         "label": "Revenue", "unit": "USD"},
        {"address": {"company": "MINI", "source": "metric", "name": "gross_margin_pct", "period_type": "FY"},
         "label": "Gross margin", "unit": "percent"},
        {"address": {"company": "MINI", "source": "breakdown", "name": "segments/North America", "period_type": "FY"},
         "label": "North America", "unit": "USD"},
        {"address": {"company": "MINI", "source": "text_figure", "name": "severance_charges", "period_type": "FY"},
         "label": "severance_charges", "unit": "USD"},
    ]
    assert all(list(entry) == ["address", "label", "unit"] for entry in answer)
    assert all(list(entry["address"]) == ["company", "source", "name", "period_type"] for entry in answer)


def test_a_series_is_answered_with_its_points(storage):
    store_values(storage, line_item("revenue", 2025, ValueWithStatus(None, "unmapped")), line_item("revenue", 2026, ValueWithStatus(1000.0)))

    answer = service_over(storage).resolve_figure(company="MINI", source="line_item", name="revenue",
                                                  period_type="FY")

    assert answer == {
        "address": {"company": "MINI", "source": "line_item", "name": "revenue", "period_type": "FY"},
        "label": "Revenue",
        "unit": "USD",
        "points": [
            {"fiscal_year": 2025, "fiscal_quarter": None, "period_end": "2025-12-31", "value": None,
             "status": "unmapped"},
            {"fiscal_year": 2026, "fiscal_quarter": None, "period_end": "2026-12-31", "value": 1000.0,
             "status": "resolved"},
        ],
    }
    assert list(answer) == ["address", "label", "unit", "points"]
    assert list(answer["points"][0]) == ["fiscal_year", "fiscal_quarter", "period_end", "value", "status"]


def test_the_list_comes_by_source_then_name_then_period_type(storage):
    store_values(storage, quarterly("revenue", FiscalPeriod("TTM", 2026, 2)), quarterly("revenue", FiscalPeriod("Q", 2026, 2)),
                 line_item("revenue", 2026), line_item("capex", 2026))
    store_metrics(storage, metric("net_margin_pct", 2026), metric("gross_margin_pct", 2026))
    store_members(storage, member(MemberOf("segments", "North America"), 2026), member(MemberOf("regions", "Asia"), 2026))
    record_text_figures(storage, text_figure("store_openings", "FY2026"), text_figure("guided_revenue", "FY2026 Q2"),
                        text_figure("guided_revenue", "FY2026"))

    answer = service_over(storage).list_figures(ticker="MINI")

    assert [tuple(entry["address"].values())[1:] for entry in answer] == [
        ("line_item", "capex", "FY"),
        ("line_item", "revenue", "FY"),
        ("line_item", "revenue", "Q"),
        ("line_item", "revenue", "TTM"),
        ("metric", "gross_margin_pct", "FY"),
        ("metric", "net_margin_pct", "FY"),
        ("breakdown", "regions/Asia", "FY"),
        ("breakdown", "segments/North America", "FY"),
        ("text_figure", "guided_revenue", "FY"),
        ("text_figure", "guided_revenue", "Q"),
        ("text_figure", "store_openings", "FY"),
    ]


def test_a_company_known_and_not_loaded_has_no_figures(storage):
    with closing(storage.open()) as store:
        store.register_company(PEER)
    service = service_over(storage)

    assert service.list_figures(ticker="PEER") == []
    with pytest.raises(UnknownFigure, match="^PEER has no line_item figure named revenue with period type FY$"):
        service.resolve_figure(company="PEER", source="line_item", name="revenue", period_type="FY")


def test_listing_an_unknown_company_is_refused(storage):
    with pytest.raises(UnknownFigure, match="^ZZZZ is not loaded$"):
        service_over(storage).list_figures(ticker="ZZZZ")


def test_the_company_is_read_without_regard_to_case(storage):
    store_values(storage, line_item("revenue", 2026))

    answer = service_over(storage).resolve_figure(company="mini", source="line_item", name="revenue",
                                                  period_type="FY")

    assert answer["address"]["company"] == "MINI"


OPERATIONS_OF = {
    "list": lambda service, company: service.list_figures(ticker=company),
    "resolve": lambda service, company: service.resolve_figure(company=company, source="line_item", name="revenue",
                                                               period_type="FY"),
}


@pytest.mark.parametrize("operation", sorted(OPERATIONS_OF))
def test_a_text_that_is_not_a_ticker_is_refused(storage, operation):
    with pytest.raises(InvalidTicker):
        OPERATIONS_OF[operation](service_over(storage), "not a ticker")


@pytest.mark.parametrize("period_type", ["M", "fy"])
def test_a_period_type_that_is_not_one_is_refused(storage, period_type):
    store_values(storage, line_item("revenue", 2026))

    with pytest.raises(ValueError, match="^period_type must be one of FY, Q, TTM$"):
        service_over(storage).resolve_figure(company="MINI", source="line_item", name="revenue",
                                             period_type=period_type)


def test_an_unknown_company_is_named_before_a_bad_period_type(storage):
    with pytest.raises(UnknownFigure, match="^ZZZZ is not loaded$"):
        service_over(storage).resolve_figure(company="ZZZZ", source="line_item", name="revenue", period_type="M")


@pytest.mark.parametrize("source", ["kpi", "nonsense"])
def test_a_source_not_given_is_refused_and_lists_the_four(storage, source):
    with pytest.raises(UnknownFigure, match=f"^{source} is not a figure source; use one of {THE_FOUR}$"):
        service_over(storage).resolve_figure(company="MINI", source=source, name="revenue", period_type="FY")


def test_a_source_is_refused_before_a_bad_period_type(storage):
    with pytest.raises(UnknownFigure, match=f"^nonsense is not a figure source; use one of {THE_FOUR}$"):
        service_over(storage).resolve_figure(company="MINI", source="nonsense", name="revenue", period_type="M")


class CountingReader:
    def __init__(self, reader, storage: "CountingStorage") -> None:
        self._reader = reader
        self._storage = storage

    def transaction(self):
        self._storage.transactions += 1
        return self._reader.transaction()

    def __getattr__(self, name: str):
        return getattr(self._reader, name)


class CountingStorage:
    def __init__(self, storage: InMemoryStorage) -> None:
        self._storage = storage
        self.opened_for_writing = 0
        self.opened_read_only = 0
        self.transactions = 0

    def open(self):
        self.opened_for_writing += 1
        return self._storage.open()

    def open_read_only(self):
        self.opened_read_only += 1
        return CountingReader(self._storage.open_read_only(), self)


REQUESTS = {
    "list": lambda service: service.list_figures(ticker="MINI"),
    "resolve": lambda service: service.resolve_figure(company="MINI", source="text_figure",
                                                      name="severance_charges", period_type="FY"),
}


@pytest.mark.parametrize("request_kind", sorted(REQUESTS))
def test_the_operations_only_read(storage, request_kind):
    store_one_of_each_source(storage)
    counting = CountingStorage(storage)

    REQUESTS[request_kind](service_over(counting))

    assert counting.opened_for_writing == 0


@pytest.mark.parametrize("request_kind", sorted(REQUESTS))
def test_one_request_reads_in_one_transaction(storage, request_kind):
    store_one_of_each_source(storage)
    counting = CountingStorage(storage)

    REQUESTS[request_kind](service_over(counting))

    assert (counting.opened_read_only, counting.transactions) == (1, 1)

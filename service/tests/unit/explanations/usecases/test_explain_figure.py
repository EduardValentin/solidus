from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from fakes import InMemoryStorage
from solidus.explanations.ports.facade import Entry
from solidus.explanations.usecases.facade import entries, ExplanationService
from solidus.explanations.usecases.worked_formula import worked_formula
from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.figures.facade import compute_metrics, growth_metrics
from solidus.kernel.facade import (
    BreakdownFigure,
    Company,
    FigureAddress,
    LineItemValue,
    METRIC_NAMES,
    MetricValue,
    TextFigure,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
MINI = Company("MINI", "0000000002", "Mini Corp", "1231")
Period = tuple[str, int, int | None]


def fy(year: int) -> Period:
    return "FY", year, None


def quarter(year: int, number: int) -> Period:
    return "Q", year, number


def trailing(year: int, number: int) -> Period:
    return "TTM", year, number


def line_items(period: Period, status: str = "resolved", **values: float | None) -> list[LineItemValue]:
    period_type, year, number = period
    period_end = date(year, 3 * (number or 4), 28)
    return [LineItemValue(name, period_type, year, number, period_end, value, status, None, "")
            for name, value in values.items()]


@pytest.fixture
def storage() -> InMemoryStorage:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.upsert_company(MINI, NOW)
    return storage


def store_computed(storage: InMemoryStorage, *values: LineItemValue, ticker: str = "MINI") -> None:
    metrics = compute_metrics(values)
    with closing(storage.open()) as store:
        store.replace_values(ticker, values)
        store.replace_metrics(ticker, [*metrics, *growth_metrics(values, metrics)])


def formula_of(storage: InMemoryStorage, name: str, period_type: str = "FY", source: str = "metric") -> dict | None:
    with closing(storage.open_read_only()) as reader, reader.transaction():
        address = FigureAddress("MINI", source, name, period_type)
        return worked_formula(store_figure_sources(reader), reader.metrics("MINI"), address)


def test_a_metric_shows_its_formula_with_the_latest_inputs(storage):
    store_computed(storage,
                   *line_items(fy(2024), operating_income=10.0, revenue=100.0),
                   *line_items(fy(2025), operating_income=30.0, revenue=200.0),
                   *line_items(fy(2026), "unmapped", operating_income=None, revenue=None))

    assert formula_of(storage, "operating_margin_pct") == {
        "text": "Operating income ÷ Revenue × 100",
        "fiscal_year": 2025,
        "fiscal_quarter": None,
        "inputs": [
            {"name": "operating_income", "label": "Operating income", "unit": "USD", "value": 30.0,
             "status": "resolved", "counted_as_zero": False, "text": "0"},
            {"name": "revenue", "label": "Revenue", "unit": "USD", "value": 200.0,
             "status": "resolved", "counted_as_zero": False, "text": "0"},
        ],
        "result": 15.0,
        "result_text": "15.0%",
    }


def test_a_quarterly_metric_shows_the_inputs_of_the_latest_quarter(storage):
    store_computed(storage,
                   *line_items(fy(2025), operating_income=30.0, revenue=200.0),
                   *line_items(quarter(2025, 4), operating_income=6.0, revenue=60.0),
                   *line_items(quarter(2026, 1), operating_income=5.0, revenue=50.0),
                   *line_items(quarter(2026, 2), operating_income=9.0, revenue=60.0))

    found = formula_of(storage, "operating_margin_pct", "Q")

    assert (found["fiscal_year"], found["fiscal_quarter"], found["result"]) == (2026, 2, 15.0)
    assert [each["value"] for each in found["inputs"]] == [9.0, 60.0]


@pytest.mark.parametrize("reported,text", [
    ({"gross_profit": 80.0, "revenue": 200.0}, "Gross profit ÷ Revenue × 100"),
    ({"cost_of_revenue": 120.0, "revenue": 200.0}, "(Revenue − Cost of revenue) ÷ Revenue × 100"),
])
def test_the_formula_shown_is_the_one_the_value_came_from(storage, reported, text):
    store_computed(storage, *line_items(fy(2025), **reported))

    found = formula_of(storage, "gross_margin_pct")

    assert (found["text"], found["result"]) == (text, 40.0)
    assert {each["name"]: each["value"] for each in found["inputs"]} == reported


def test_the_result_is_the_stored_value_and_not_one_worked_out_again(storage):
    with closing(storage.open()) as store:
        store.replace_values("MINI", line_items(fy(2025), operating_income=30.0, revenue=200.0))
        store.replace_metrics("MINI", [
            MetricValue("operating_margin_pct", *fy(2025), 15.5, ("operating_income", "revenue"))])

    assert formula_of(storage, "operating_margin_pct")["result"] == 15.5


def test_an_input_counted_as_zero_is_named(storage):
    store_computed(storage,
                   *line_items(fy(2025), long_term_debt=50.0),
                   *line_items(fy(2025), "not_reported", current_debt=None))

    found = formula_of(storage, "total_debt")

    assert found["result"] == 50.0
    assert [(each["name"], each["value"], each["status"], each["counted_as_zero"]) for each in found["inputs"]] == [
        ("long_term_debt", 50.0, "resolved", False),
        ("current_debt", None, "not_reported", True),
    ]


@pytest.mark.parametrize("name,label,values", [
    ("revenue", "Revenue", {"revenue": (80.0, 100.0)}),
    ("eps", None, {"net_income": (80.0, 100.0), "diluted_shares": (10.0, 10.0)}),
    ("fcf", None, {"cfo": (90.0, 115.0), "capex": (10.0, 15.0)}),
])
def test_growth_shows_the_value_a_year_before(storage, name, label, values):
    store_computed(storage,
                   *line_items(fy(2024), **{each: pair[0] for each, pair in values.items()}),
                   *line_items(fy(2025), **{each: pair[1] for each, pair in values.items()}))

    found = formula_of(storage, f"{name}_growth_pct")

    latest, before = found["inputs"]
    said = latest["label"]
    assert (found["text"], found["result"]) == (f"({said} − {said} a year before) ÷ {said} a year before × 100", 25.0)
    assert (latest["name"], before["name"]) == (name, name)
    assert label is None or latest["label"] == label
    assert before["label"] == f"{latest['label']}, a year before"
    assert latest["value"] == before["value"] * 1.25


def test_quarterly_growth_shows_the_same_quarter_a_year_before(storage):
    store_computed(storage,
                   *line_items(quarter(2025, 2), revenue=80.0),
                   *line_items(quarter(2026, 1), revenue=70.0),
                   *line_items(quarter(2026, 2), revenue=100.0))

    assert [each["value"] for each in formula_of(storage, "revenue_growth_pct", "Q")["inputs"]] == [100.0, 80.0]


def test_trailing_growth_shows_the_stored_value_a_year_before(storage):
    store_computed(storage,
                   *line_items(trailing(2025, 2), revenue=320.0),
                   *line_items(trailing(2026, 2), revenue=400.0))

    assert [each["value"] for each in formula_of(storage, "revenue_growth_pct", "TTM")["inputs"]] == [400.0, 320.0]


def test_trailing_growth_adds_up_four_quarters_when_no_value_is_stored(storage):
    earlier = [quarter(2024, 3), quarter(2024, 4), quarter(2025, 1), quarter(2025, 2)]
    store_computed(storage,
                   *(each for number, period in enumerate(earlier)
                     for each in line_items(period, revenue=50.0 + 20.0 * number)),
                   *line_items(quarter(2025, 3), revenue=999.0),
                   *line_items(trailing(2026, 2), revenue=400.0))

    found = formula_of(storage, "revenue_growth_pct", "TTM")

    assert [(each["value"], each["status"]) for each in found["inputs"]] == [
        (400.0, "resolved"), (320.0, "computed")]
    assert found["result"] == 25.0


def test_a_compound_growth_metric_has_no_formula(storage):
    store_computed(storage, *line_items(fy(2022), revenue=80.0), *line_items(fy(2025), revenue=100.0))

    assert formula_of(storage, "revenue_growth_3y_pct") is None


def test_a_metric_with_no_value_has_no_formula(storage):
    store_computed(storage, *line_items(fy(2025), revenue=100.0))

    assert formula_of(storage, "operating_margin_pct") is None


def test_a_line_item_has_no_formula(storage):
    store_computed(storage, *line_items(fy(2025), revenue=100.0))

    assert formula_of(storage, "revenue", source="line_item") is None


def annual_revenue(values: dict[int, float | None]) -> list[LineItemValue]:
    return [each for year, value in values.items() for each in line_items(fy(year), revenue=value)]


def explain(storage, name: str = "revenue", source: str = "line_item", period_type: str = "FY",
            meanings: tuple = (), ticker: str = "MINI") -> dict:
    service = ExplanationService(storage, store_figure_sources, meanings)
    return service.explain_figure(ticker=ticker, source=source, name=name, period_type=period_type)


def texts_of(entry: Entry) -> dict:
    return {"what": entry.what, "why_it_matters": entry.why_it_matters, "watch_out": entry.watch_out}


def test_a_figure_is_explained_whole(storage):
    store_computed(storage, *annual_revenue({2023: 90.0, 2024: 70.0, 2025: 80.0}))

    assert explain(storage, ticker="mini") == {
        "address": {"company": "MINI", "source": "line_item", "name": "revenue", "period_type": "FY"},
        "label": "Revenue",
        "unit": "USD",
        "entry": texts_of(entries("line_item")["revenue"]),
        "formula": None,
        "history": {
            "period_type": "FY",
            "periods": 3,
            "lowest": {"value": 70.0, "fiscal_year": 2024, "text": "0"},
            "highest": {"value": 90.0, "fiscal_year": 2023, "text": "0"},
            "latest": {"value": 80.0, "fiscal_year": 2025, "text": "0"},
            "median": 80.0,
            "median_text": "0",
            "position": "at_median",
        },
        "peers": [],
    }


def test_a_metric_is_explained_with_its_formula(storage):
    store_computed(storage, *line_items(fy(2025), operating_income=30.0, revenue=200.0))

    found = explain(storage, "operating_margin_pct", "metric")

    assert found["entry"] == texts_of(entries("metric")["operating_margin_pct"])
    assert found["formula"]["result"] == 15.0


def test_the_history_is_null_below_three_values(storage):
    store_computed(storage, *annual_revenue({2023: None, 2024: 70.0, 2025: 80.0}))

    assert explain(storage)["history"] is None


def test_the_history_holds_the_latest_ten_values_that_are_not_empty(storage):
    values = {year: float(year) for year in range(2014, 2026)}
    store_computed(storage, *annual_revenue({**values, 2020: None}))

    history = explain(storage)["history"]

    assert (history["periods"], history["lowest"]["fiscal_year"], history["position"]) == (10, 2015, "highest")


def test_a_repeated_lowest_or_highest_names_its_latest_year(storage):
    store_computed(storage, *annual_revenue({2021: 70.0, 2022: 90.0, 2023: 70.0, 2024: 90.0, 2025: 80.0}))

    history = explain(storage)["history"]

    assert (history["lowest"]["fiscal_year"], history["highest"]["fiscal_year"]) == (2023, 2024)


def test_a_quarterly_figure_sits_in_its_annual_history(storage):
    store_computed(storage, *annual_revenue({2023: 90.0, 2024: 70.0, 2025: 80.0}),
                   *line_items(quarter(2026, 1), revenue=20.0))

    history = explain(storage, period_type="Q")["history"]

    assert (history["period_type"], history["latest"]) == ("FY", {"value": 80.0, "fiscal_year": 2025, "text": "0"})


def test_a_figure_with_no_annual_values_uses_the_series_asked_for(storage):
    store_computed(storage, *(each for number in (1, 2, 3)
                              for each in line_items(quarter(2025, number), revenue=10.0 * number)))

    history = explain(storage, period_type="Q")["history"]

    assert (history["period_type"], history["periods"], history["latest"]["value"]) == ("Q", 3, 30.0)


def link_peer(storage: InMemoryStorage, ticker: str, loaded: bool, *values: LineItemValue) -> None:
    with closing(storage.open()) as store:
        store.register_company(Company(ticker, "0000000003", f"{ticker} Inc", "1231"))
        store.link_peer("MINI", ticker)
        if loaded:
            store.mark_loaded(ticker, NOW)
    store_computed(storage, *values, ticker=ticker)


def test_each_peer_is_listed_with_its_value_or_the_reason(storage):
    store_computed(storage, *annual_revenue({2025: 80.0}), *line_items(quarter(2026, 1), revenue=20.0))
    link_peer(storage, "AAA", True, *annual_revenue({2024: 500.0, 2025: None}))
    link_peer(storage, "BBB", False)
    link_peer(storage, "CCC", True, *annual_revenue({2025: None}))
    link_peer(storage, "DDD", True)
    link_peer(storage, "EEE", False, *annual_revenue({2025: 600.0}))
    expected = [
        {"company": "AAA", "name": "AAA Inc", "value": 500.0, "fiscal_year": 2024, "text": "0", "missing": None},
        {"company": "BBB", "name": "BBB Inc", "value": None, "fiscal_year": None, "text": None, "missing": "BBB is not loaded"},
        {"company": "CCC", "name": "CCC Inc", "value": None, "fiscal_year": None, "text": None,
         "missing": "CCC has no line_item figure named revenue"},
        {"company": "DDD", "name": "DDD Inc", "value": None, "fiscal_year": None, "text": None,
         "missing": "DDD has no line_item figure named revenue"},
        {"company": "EEE", "name": "EEE Inc", "value": 600.0, "fiscal_year": 2025, "text": "0", "missing": None},
    ]

    assert explain(storage)["peers"] == expected
    assert explain(storage, period_type="Q")["peers"] == expected


def store_member(storage: InMemoryStorage) -> None:
    with closing(storage.open()) as store:
        store.replace_breakdown_figures("MINI", [
            BreakdownFigure("segments", "North America", 0, 2025, date(2025, 12, 31), 60.0, None, None)])


def store_text_figure(storage: InMemoryStorage) -> None:
    with closing(storage.open()) as store:
        store.add_text_figure("MINI", TextFigure("store_count", "FY2025", 12.0, "count", "MINI/a.md", None, "0" * 64))


def test_a_breakdown_member_is_explained_by_its_kind(storage):
    store_member(storage)
    link_peer(storage, "AAA", True)

    found = explain(storage, "segments/North America", "breakdown")

    assert (found["label"], found["entry"]) == ("North America", texts_of(entries("breakdown")["segments"]))
    assert (found["formula"], found["peers"]) == (None, [])


class StoreCountMeaning:
    source = "text_figure"

    def meaning(self, company: str, name: str) -> Entry | None:
        return Entry(f"The stores {company} runs.", None) if name == "store_count" else None


class SilentMeaning:
    source = "text_figure"

    def meaning(self, company: str, name: str) -> Entry | None:
        return None


def test_a_meaning_source_answers_before_the_source_entry(storage):
    store_text_figure(storage)

    answered = explain(storage, "store_count", "text_figure", meanings=(SilentMeaning(), StoreCountMeaning()))
    unanswered = explain(storage, "store_count", "text_figure", meanings=(SilentMeaning(),))

    assert answered["entry"] == {"what": "The stores MINI runs.", "why_it_matters": None, "watch_out": None}
    assert unanswered["entry"] == texts_of(entries("source")["text_figure"])


def test_a_meaning_source_is_not_asked_about_another_source(storage):
    store_member(storage)

    found = explain(storage, "segments/North America", "breakdown", meanings=(StoreCountMeaning(),))

    assert found["entry"] == texts_of(entries("breakdown")["segments"])


def test_a_stored_name_the_catalogue_does_not_know_has_no_entry(storage):
    with closing(storage.open()) as store:
        store.replace_metrics("MINI", [MetricValue("made_up", *fy(2025), 1.0, ("revenue",))])

    found = explain(storage, "made_up", "metric")

    assert (found["entry"], found["formula"]) == (None, None)


@pytest.mark.parametrize("asked,error,sentence", [
    ({"ticker": "ZZZZ"}, UnknownFigure, "ZZZZ is not loaded"),
    ({"source": "metrics"}, UnknownFigure,
     "metrics is not a figure source; use one of line_item, metric, breakdown, text_figure"),
    ({"period_type": "M"}, ValueError, "period_type must be one of FY, Q, TTM"),
    ({"name": "revenu"}, UnknownFigure, "MINI has no line_item figure named revenu with period type FY"),
])
def test_an_unknown_figure_is_refused_with_the_resolvers_sentence(storage, asked, error, sentence):
    store_computed(storage, *annual_revenue({2025: 80.0}))

    with pytest.raises(error) as refused:
        explain(storage, **asked)

    assert str(refused.value) == sentence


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
        self.opened_read_only = 0
        self.transactions = 0

    def open_read_only(self):
        self.opened_read_only += 1
        return CountingReader(self._storage.open_read_only(), self)


def test_one_request_reads_in_one_transaction(storage):
    store_computed(storage, *line_items(fy(2025), operating_income=30.0, revenue=200.0))
    link_peer(storage, "AAA", True, *line_items(fy(2025), operating_income=40.0, revenue=200.0))
    counting = CountingStorage(storage)

    assert explain(counting, "operating_margin_pct", "metric")["peers"][0]["value"] == 20.0
    assert (counting.opened_read_only, counting.transactions) == (1, 1)


def listed(storage, kind: str, limit: int = 50, offset: int = 0) -> dict:
    return ExplanationService(storage, store_figure_sources, ()).list_explanations(
        kind=kind, limit=limit, offset=offset)


def test_the_explanations_of_a_kind_are_listed_with_their_labels(storage):
    found = listed(storage, "status")
    not_reported = entries("status")["not_reported"]

    assert (found["kind"], len(found["entries"]), found["more"]) == ("status", 11, 0)
    assert {"key": "not_reported", "label": "Not reported", **texts_of(not_reported)} in found["entries"]


def test_line_items_and_metrics_are_listed_with_their_names(storage):
    labels = {kind: {each["key"]: each["label"] for each in listed(storage, kind)["entries"]}
              for kind in ("line_item", "metric")}

    assert labels["line_item"]["diluted_shares"] == "Diluted shares"
    assert labels["metric"]["gross_margin_pct"] == "Gross margin"


def test_the_list_is_read_in_parts_and_says_how_many_more(storage):
    every = [each["key"] for each in listed(storage, "metric", limit=200)["entries"]]
    first, last = listed(storage, "metric", limit=20), listed(storage, "metric", limit=20, offset=40)

    assert len(every) == len(METRIC_NAMES) == 47
    assert ([each["key"] for each in first["entries"]], first["more"]) == (every[:20], 27)
    assert ([each["key"] for each in last["entries"]], last["more"]) == (every[40:], 0)
    assert listed(storage, "metric", offset=100) == {"kind": "metric", "entries": [], "more": 0}


@pytest.mark.parametrize("asked,sentence", [
    ({"kind": "panel"}, "panel is not a kind of explanation; use one of line_item, metric, breakdown, source, "
                        "panel_type, judgment_level, status"),
    ({"kind": "status", "limit": 0}, "limit must be between 1 and 200"),
    ({"kind": "status", "limit": 201}, "limit must be between 1 and 200"),
    ({"kind": "status", "offset": -1}, "offset must be 0 or more"),
])
def test_a_list_that_cannot_be_read_says_what_is_allowed(storage, asked, sentence):
    with pytest.raises(ValueError) as refused:
        listed(storage, **asked)

    assert str(refused.value) == sentence


def test_every_value_comes_with_its_text(storage):
    years = {2023: 40_000e6, 2024: 30_000e6, 2025: 46_398e6}
    store_computed(storage, *(each for year, revenue in years.items()
                              for each in line_items(fy(year), revenue=revenue, operating_income=revenue / 8)))
    link_peer(storage, "AAA", True, *line_items(fy(2025), revenue=200.0, operating_income=40.0))

    found = explain(storage, "operating_margin_pct", "metric")

    assert [each["text"] for each in found["formula"]["inputs"]] == ["5,800", "46,398"]
    assert found["formula"]["result_text"] == "12.5%"
    history = found["history"]
    assert [history[each]["text"] for each in ("lowest", "highest", "latest")] == ["12.5%"] * 3
    assert history["median_text"] == "12.5%"
    assert [each["text"] for each in found["peers"]] == ["20.0%"]


def test_a_value_not_reported_reads_not_reported(storage):
    store_computed(storage,
                   *line_items(fy(2025), long_term_debt=50e6),
                   *line_items(fy(2025), "not_reported", current_debt=None))

    found = explain(storage, "total_debt", "metric")

    assert [each["text"] for each in found["formula"]["inputs"]] == ["50", "not reported"]


def test_growth_after_a_year_end_change_shows_the_quarter_that_ended_a_year_before(storage):
    def ended(year: int, number: int, end: date, value: float) -> LineItemValue:
        return LineItemValue("revenue", "Q", year, number, end, value, "resolved", None, "")

    with closing(storage.open()) as store:
        store.replace_values("MINI", [ended(2024, 2, date(2024, 6, 30), 80.0), ended(2026, 1, date(2025, 6, 30), 100.0)])
        store.replace_metrics("MINI", [MetricValue("revenue_growth_pct", *quarter(2026, 1), 25.0, ("revenue",))])

    assert [each["value"] for each in formula_of(storage, "revenue_growth_pct", "Q")["inputs"]] == [100.0, 80.0]


def test_growth_with_no_quarter_a_year_before_shows_no_other_quarter_in_its_place(storage):
    with closing(storage.open()) as store:
        store.replace_values("MINI", [
            LineItemValue("revenue", "Q", year, 3, end, value, "resolved", None, "")
            for year, end, value in ((2025, date(2025, 3, 29), 80.0), (2026, date(2026, 10, 2), 100.0))])
        store.replace_metrics("MINI", [MetricValue("revenue_growth_pct", *quarter(2026, 3), 25.0, ("revenue",))])

    assert [each["value"] for each in formula_of(storage, "revenue_growth_pct", "Q")["inputs"]] == [100.0, None]

from contextlib import closing
from datetime import UTC, date, datetime

import pytest

from fakes import InMemoryStorage
from solidus.explanations.usecases.worked_formula import worked_formula
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.figures.facade import compute_metrics, growth_metrics
from solidus.kernel.facade import Company, FigureAddress, LineItemValue, MetricValue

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


def metric(name: str, period: Period, value: float | None) -> MetricValue:
    return MetricValue(name, *period, value, ())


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
        "text": "operating_income / revenue * 100",
        "fiscal_year": 2025,
        "fiscal_quarter": None,
        "inputs": [
            {"name": "operating_income", "label": "Operating income", "unit": "USD", "value": 30.0,
             "status": "resolved", "counted_as_zero": False},
            {"name": "revenue", "label": "Revenue", "unit": "USD", "value": 200.0,
             "status": "resolved", "counted_as_zero": False},
        ],
        "result": 15.0,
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
    ({"gross_profit": 80.0, "revenue": 200.0}, "gross_profit / revenue * 100"),
    ({"cost_of_revenue": 120.0, "revenue": 200.0}, "(revenue - cost_of_revenue) / revenue * 100"),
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
    assert (found["text"], found["result"]) == (f"({name} - prior({name})) / prior({name}) * 100", 25.0)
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

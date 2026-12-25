from contextlib import closing
from datetime import date

import pytest

from solidus.figure_addresses.ports.facade import UnknownFigure
from solidus.figure_addresses.usecases.facade import FigureService
from solidus.kernel.facade import FigureAddress, KpiValue
from solidus.kpis.usecases.facade import KpiFigureSource


def value(quarter, amount, year=2026):
    return KpiValue("MINI", "stores_opened", year, quarter, amount, str(amount), "units", "MINI/release.txt",
                    "passage", "0" * 64, None, None, None, "agent")


@pytest.fixture
def figures(kpi_store, storage):
    return FigureService(storage, lambda reader: (KpiFigureSource(kpi_store, reader),))


def resolved(figures, period_type="Q"):
    return figures.resolve_figure(company="MINI", source="kpi", name="stores_opened", period_type=period_type)


def test_a_kpi_resolves_like_a_line_item(define, figures, kpi_store):
    define()
    kpi_store.save_value(value(2, 7.0))
    kpi_store.save_value(value(1, 5.0))

    series = resolved(figures)

    assert (series["address"]["source"], series["label"], series["unit"]) == ("kpi", "Stores opened", "count")
    assert [(point["fiscal_quarter"], point["value"], point["status"]) for point in series["points"]] == [
        (1, 5.0, "resolved"), (2, 7.0, "resolved")]
    with pytest.raises(UnknownFigure):
        resolved(figures, "FY")


def test_a_kpi_with_no_value_is_listed(define, figures):
    define()

    assert figures.list_figures(ticker="MINI") == [
        {"address": {"company": "MINI", "source": "kpi", "name": "stores_opened", "period_type": "Q"},
         "label": "Stores opened", "unit": "count"}]
    assert resolved(figures)["points"] == []


def test_a_point_carries_the_period_end_of_the_statements(define, kpi_store, storage):
    define()
    kpi_store.save_value(value(1, 5.0))
    kpi_store.save_value(value(4, 9.0, year=2030))

    with closing(storage.open_read_only()) as reader:
        found = KpiFigureSource(kpi_store, reader).series(FigureAddress("MINI", "kpi", "stores_opened", "Q"))

    assert [point.period_end for point in found.points] == [date(2026, 3, 31), None]

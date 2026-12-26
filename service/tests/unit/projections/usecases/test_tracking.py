from collections import Counter
from dataclasses import replace
from datetime import date

import pytest

from fakes import FakeProseCheck, InMemoryKpiStore, InMemoryProjectionStore, InMemoryStorage
from port_contracts.projection_store import ALFA, ALL_CASES, LATER, node, nodes_of, projection, save
from solidus.companies.ports.facade import NotFound
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.kernel.facade import (
    CaseValues,
    Company,
    FigureAddress,
    FigurePoint,
    FigureSeries,
    KpiDefinition,
    KpiValue,
    LineItemValue,
)
from solidus.kpis.usecases.facade import KpiFigureSource
from solidus.projections.ports.facade import NoProjection
from solidus.projections.usecases.facade import ProjectionService
from solidus.projections.usecases.tracking import judged_periods

BASE = 2026
ASSUMED = (100.0, 200.0, 300.0, 400.0, 500.0)
NOTHING_SINCE_THE_BASE = "nothing was reported after FY2026"


def series(period_type, *points):
    address = FigureAddress("ALFA", "line_item", "revenue", period_type)
    return FigureSeries(address, "Revenue", "USD", tuple(
        FigurePoint(fiscal_year, quarter, None, value, "resolved") for fiscal_year, quarter, value in points))


def annual(*values):
    return series("FY", *((fiscal_year, None, value) for fiscal_year, value in values))


def judged(annual_series=None, trailing_series=None):
    return judged_periods(ASSUMED, BASE, annual_series, trailing_series, "USD", "higher")


def test_the_latest_completed_year_since_the_base_year_is_compared():
    answer = judged(annual((2027, 10.0), (2028, 201.0), (2029, None), (2032, 900.0)))

    assert answer["completed"] == {"fiscal_year": 2028, "assumed": 200.0, "reported": 201.0, "status": "on_track"}
    assert (answer["status"], answer["reason"], answer["in_progress"]) == ("on_track", "", None)


def test_a_year_before_the_base_year_is_ignored():
    answer = judged(annual((2025, 100.0), (2026, 100.0)), series("TTM", (2026, 2, 100.0)))

    assert (answer["completed"], answer["in_progress"], answer["status"]) == (None, None, "no_data")


def test_a_year_in_progress_is_judged_on_its_trailing_twelve_months():
    trailing = series("TTM", (2027, 3, 1.0), (2028, 1, 150.0), (2028, 2, 250.0), (2028, 3, None))

    answer = judged(annual((2027, 100.0)), trailing)

    assert answer["in_progress"] == {"fiscal_year": 2028, "fiscal_quarter": 2, "assumed": 200.0, "reported": 250.0,
                                     "status": "ahead", "in_progress": True}
    assert (answer["completed"]["status"], answer["status"]) == ("on_track", "on_track")


def test_a_year_in_progress_is_counted_when_no_year_is_completed():
    answer = judged(trailing_series=series("TTM", (2027, 1, 50.0)))

    assert (answer["completed"], answer["status"], answer["reason"]) == (None, "behind", "")


def test_a_fourth_quarter_trailing_value_is_not_a_year_in_progress():
    answer = judged(annual((2027, 100.0)), series("TTM", (2028, 4, 200.0)))

    assert answer["in_progress"] is None


def test_a_trailing_value_of_a_completed_year_is_not_a_year_in_progress():
    answer = judged(annual((2028, 200.0)), series("TTM", (2028, 3, 200.0), (2027, 3, 100.0)))

    assert answer["in_progress"] is None


def test_nothing_reported_since_the_base_year_reads_no_data():
    assert judged(annual((2026, 100.0), (2027, None))) == {
        "status": "no_data", "reason": NOTHING_SINCE_THE_BASE, "completed": None, "in_progress": None}


def test_a_year_without_an_assumed_value_reads_no_data():
    answer = judged_periods((), BASE, annual((2027, 100.0)), None, "USD", "higher")

    assert answer["completed"] == {"fiscal_year": 2027, "assumed": None, "reported": 100.0, "status": "no_data"}
    assert (answer["status"], answer["reason"]) == ("no_data", "")


def address(name, source="line_item", period_type="FY"):
    return FigureAddress(ALFA, source, name, period_type)


def reported(line_item, value, fiscal_year=2027, period_type="FY", quarter=None):
    return LineItemValue(line_item, period_type, fiscal_year, quarter, date(fiscal_year, 12, 31), value, "resolved",
                         None, "")


class CountingFigures:
    def __init__(self, storage, sources_of):
        self._figures = FigureService(storage, sources_of)
        self.read = Counter()

    def series(self, wanted):
        self.read[wanted] += 1
        return self._figures.series(wanted)


class Desk:
    def __init__(self, *values, loaded=True, sources_of=store_figure_sources):
        storage = InMemoryStorage()
        company = storage.open()
        company.upsert_company(Company(ALFA, "0000000001", "Alfa Corp", "1231"), LATER)
        if loaded:
            company.mark_loaded(ALFA, LATER)
        company.replace_values(ALFA, values)
        self.store = InMemoryProjectionStore()
        self.figures = CountingFigures(storage, sources_of)
        self.service = ProjectionService(self.store, storage, self.figures, lambda: LATER, FakeProseCheck())

    def track(self, saved):
        save(self.store, saved)
        return self.service.read_projection_tracking(company="alfa")


def tracked(*changed, **fields):
    replaced = {each.name: each for each in changed}
    nodes = tuple(replaced.pop(each.name, each) for each in nodes_of())
    return projection(nodes=(*nodes, *replaced.values()), **fields)


def assumptions(answer, case="base"):
    cases = {each["case"]: each for each in answer["cases"]}
    return {each["node"]: each for each in cases[case]["assumptions"]}


def test_an_assumption_whose_figure_is_gone_reads_no_data():
    desk = Desk(reported("revenue", 1000.0))
    gone = node("net_income", reported=address("net_income", period_type="TTM"))

    answer = desk.track(tracked(gone))

    assert assumptions(answer)["net_income"] == {
        "node": "net_income", "label": "net income", "unit": "USD", "better": "higher",
        "reported": {"source": "line_item", "name": "net_income", "period_type": "TTM"},
        "status": "no_data", "reason": "the figure line_item/net_income TTM is no longer stored",
        "completed": None, "in_progress": None}
    assert assumptions(answer)["revenue"]["status"] == "on_track"


def test_a_kpi_assumption_is_tracked_like_a_line_item():
    kpis = InMemoryKpiStore()
    kpis.save_definition(KpiDefinition(ALFA, "stores_total", "Stores", "Counts new stores.", "count", "FY",
                                       "press_release"))
    kpis.save_value(KpiValue(ALFA, "stores_total", 2027, None, 1200.0, "1,200", "units", "ALFA/a.md", "1,200",
                             "fingerprint", None, None, None, "agent"))
    desk = Desk(reported("revenue", 1000.0),
                sources_of=lambda reader: (*store_figure_sources(reader), KpiFigureSource(kpis, reader)))

    answer = desk.track(tracked(node("free_cash_flow", unit="count", reported=address("stores_total", "kpi"))))

    stores = assumptions(answer)["free_cash_flow"]
    assert stores["reported"] == {"source": "kpi", "name": "stores_total", "period_type": "FY"}
    assert (stores["completed"]["reported"], stores["status"]) == (1200.0, "ahead")


def test_the_completed_and_the_running_year_come_from_the_figure_whatever_period_the_node_names():
    desk = Desk(reported("revenue", 1000.0), reported("revenue", 800.0, 2028, "TTM", 2),
                reported("revenue", 250.0, 2028, "Q", 2))

    answer = desk.track(tracked(node("revenue", reported=address("revenue", period_type="Q"))))

    revenue = assumptions(answer)["revenue"]
    assert (revenue["completed"]["reported"], revenue["in_progress"]["reported"]) == (1000.0, 800.0)
    assert (revenue["status"], revenue["in_progress"]["assumed"]) == ("on_track", 1001.0)


def test_the_counts_per_status_add_up_to_the_tracked_assumptions():
    desk = Desk(reported("revenue", 1000.0), reported("net_income", 500.0), reported("diluted_shares", 200.0))

    answer = desk.track(tracked(
        node("net_income", reported=address("net_income")),
        node("diluted_shares", better="lower", reported=address("diluted_shares")),
        node("free_cash_flow", reported=address("free_cash_flow"))))

    [case] = answer["cases"]
    assert case["counts"] == {"ahead": 1, "on_track": 1, "behind": 1, "no_data": 1}
    assert sum(case["counts"].values()) == len(case["assumptions"])


def test_an_assumption_without_a_reported_figure_is_not_tracked():
    answer = Desk(reported("revenue", 1000.0), reported("net_income", 150.0)).track(tracked())

    assert list(assumptions(answer)) == ["revenue"]


def test_a_computed_node_is_not_tracked():
    computed = node("gross_profit", formula="revenue * gross_margin / 100", reported=address("gross_profit"))

    answer = Desk(reported("gross_profit", 400.0)).track(tracked(computed))

    assert list(assumptions(answer)) == ["revenue"]


def test_the_rule_and_tolerance_are_returned_in_words():
    answer = Desk().track(tracked())

    assert (answer["company"], answer["base_fiscal_year"]) == (ALFA, 2026)
    assert answer["tolerance"] == {"relative_pct": 5.0, "points_for_percent": 1.0}
    assert answer["rule"] == (
        "Each assumption is compared with what the company reported for the latest completed fiscal year "
        "since FY2026. It is on track when the reported value is within 5% of the assumed value, or within "
        "1.0 point for a percentage; ahead when it is better by more; behind when it is worse by more; "
        "no data when nothing was reported. A year in progress is judged on its trailing twelve months "
        "and is labelled as in progress.")


def test_each_valued_case_has_its_own_statuses():
    desk = Desk(reported("revenue", 1000.0))
    saved = tracked(cases=ALL_CASES)
    for case, revenue in (("bull", 1200.0), ("bear", 800.0)):
        values = {**saved.values[case].values, "revenue": (revenue,) * 5}
        saved = replace(saved, values={**saved.values, case: CaseValues(case, values)})

    answer = desk.track(saved)

    assert [(case["case"], case["assumptions"][0]["status"]) for case in answer["cases"]] == [
        ("bull", "behind"), ("base", "on_track"), ("bear", "ahead")]
    assert set(desk.figures.read.values()) == {1}


def test_only_valued_cases_are_returned():
    assert Desk().track(tracked(cases=()))["cases"] == []


@pytest.mark.parametrize(("desk", "refusal", "sentence"), [
    (Desk(loaded=False), NotFound, "ALFA is not loaded"),
    (Desk(), NoProjection, "ALFA has no projection"),
])
def test_tracking_without_a_loaded_company_or_a_projection_is_refused(desk, refusal, sentence):
    with pytest.raises(refusal, match=sentence):
        desk.service.read_projection_tracking(company="alfa")


def test_no_year_is_compared_once_the_year_end_moved():
    def ended(*points):
        return FigureSeries(FigureAddress("ALFA", "line_item", "revenue", "FY"), "Revenue", "USD", tuple(
            FigurePoint(end.year, None, end, 100.0, "resolved") for end in points))

    answer = judged(ended(date(2026, 12, 31), date(2028, 3, 31)), series("TTM", (2029, 1, 300.0)))

    assert (answer["status"], answer["completed"], answer["in_progress"]) == ("no_data", None, None)
    assert answer["reason"] == ("the fiscal year end moved after FY2026, so no reported year matches a projected one")
    assert judged(ended(date(2026, 12, 31), date(2027, 12, 31)))["status"] == "on_track"

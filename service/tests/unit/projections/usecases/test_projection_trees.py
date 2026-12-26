from datetime import UTC, date, datetime, timedelta

import pytest

from fakes import FakeProseCheck, InMemoryProjectionStore, InMemoryStorage
from solidus.companies.ports.facade import NotFound
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.kernel.facade import (
    Company,
    DERIVED_FIGURES,
    FigureAddress,
    Filing,
    LineItemValue,
    ProjectionNode,
    ProjectionRefused,
    Split,
    TextFigure,
)
from solidus.projections.ports.facade import NoProjection
from solidus.projections.usecases.base_year import (
    base_values,
    choose_base_year,
    price_problems,
    read_company,
    split_problems,
    tracked_series,
)
from solidus.projections.usecases.facade import ProjectionService

MINI = Company("MINI", "0000000002", "Mini Corp", "1231")
LOADED_AT = datetime(2026, 12, 20, 9, 0, tzinfo=UTC)
YEAR_END = date(2026, 12, 31)
SPLIT_REFUSAL = ("MINI's share count for FY2026 is from before the share split of 2027-06-01; "
                 "collect again after the next quarterly filing")
NO_PRICE = "MINI has no closing price; collect it with collect_price"


def annual(line_item, value, fiscal_year=2026, detail=""):
    status = "unmapped" if value is None else "resolved"
    return LineItemValue(line_item, "FY", fiscal_year, None, date(fiscal_year, 12, 31), value, status, None, detail)


ANNUAL_VALUES = (
    annual("revenue", 800.0, 2024), annual("revenue", 900.0, 2025), annual("revenue", 1000.0),
    annual("net_income", 150.0), annual("diluted_shares", 100.0),
)


def collected(*values, price=50.0, splits=(), filed=date(2027, 2, 10)):
    storage = InMemoryStorage()
    store = storage.open()
    store.upsert_company(MINI, LOADED_AT)
    store.mark_loaded("MINI", LOADED_AT)
    store.replace_values("MINI", values or ANNUAL_VALUES)
    store.replace_filings("MINI", [Filing("0000000002-27-000001", "10-K", filed, YEAR_END, "mini.htm", "")])
    store.replace_splits("MINI", splits)
    if price is not None:
        store.set_price("MINI", date(2026, 12, 18), price, "test")
    return storage


def tracked(name, source="line_item", period_type="FY", **fields):
    address = FigureAddress("MINI", source, fields.pop("reported_name", name), period_type)
    return ProjectionNode(name, name, "USD", reported=address, **fields)


def base_of(storage, *nodes, fiscal_year=2026):
    series = tracked_series(FigureService(storage, store_figure_sources), nodes)
    return base_values(nodes, series, fiscal_year)


def test_the_base_year_comes_from_the_reported_figures():
    storage = collected()
    storage.open().add_text_figure("MINI", TextFigure(
        "stores", "FY2026", 12.0, "count", "MINI/web/results.md", "12 stores", None, None, None))
    nodes = (tracked("revenue", base_value=1.0), tracked("stores", "text_figure"))

    assert base_of(storage, *nodes) == {"revenue": 1000.0, "stores": 12.0}
    assert base_of(storage, *nodes, fiscal_year=2025) == {"revenue": 900.0}


def test_a_node_without_a_reported_figure_uses_its_base_value():
    storage = collected(annual("revenue", 1000.0), annual("net_income", None))
    nodes = (
        ProjectionNode("exit_multiple", "Multiple", "ratio", base_value=20.0),
        ProjectionNode("free_cash_flow", "Free cash flow", "USD"),
        tracked("net_income", base_value=140.0),
        tracked("quarterly", period_type="Q", reported_name="revenue", base_value=7.0),
    )

    assert base_of(storage, *nodes) == {"exit_multiple": 20.0, "net_income": 140.0, "quarterly": 7.0}


def test_a_quarterly_figure_is_no_base_value():
    quarter = LineItemValue("revenue", "Q", 2026, 4, YEAR_END, 300.0, "resolved", None, "")

    assert base_of(collected(quarter), tracked("revenue", period_type="Q", base_value=1000.0)) == {"revenue": 1000.0}


@pytest.mark.parametrize(("given", "stored", "expected"), [
    (None, None, (2026, [])),
    (None, 2025, (2025, [])),
    (None, 2019, (2019, [])),
    (2024, 2025, (2024, [])),
    (2030, None, (2030, ["MINI has no annual revenue for FY2030; use a fiscal year from FY2024 to FY2026"])),
])
def test_the_base_year_is_the_given_the_stored_or_the_latest_with_revenue(given, stored, expected):
    values = (*ANNUAL_VALUES, annual("revenue", None, 2027))

    assert choose_base_year(read_company(collected(*values), "MINI"), given, stored) == expected


def test_a_company_without_annual_revenue_has_no_base_year():
    company = read_company(collected(annual("net_income", 150.0)), "MINI")

    assert choose_base_year(company, None, None) == (
        None, ["MINI has no annual revenue; collect it with collect_company"])


def split_refusal(storage, fiscal_year=2026):
    return split_problems(read_company(storage, "MINI"), fiscal_year)


def test_a_share_count_from_before_a_split_is_refused():
    later = [Split(date(2027, 6, 1), 2.0), Split(date(2027, 9, 1), 3.0)]
    restated = annual("diluted_shares", 200.0, detail="restated for a 2-for-1 split")

    assert split_refusal(collected(splits=later)) == [SPLIT_REFUSAL]
    assert split_refusal(collected(splits=[Split(date(2027, 2, 10), 2.0)])) == []
    assert split_refusal(collected(annual("revenue", 1000.0), restated, splits=later)) == []
    assert split_refusal(collected(splits=later), 2025) == []


def test_a_company_without_a_price_is_refused():
    assert price_problems(read_company(collected(price=None), "MINI")) == [NO_PRICE]
    assert price_problems(read_company(collected(), "MINI")) == []


def test_a_company_that_is_not_loaded_is_refused():
    storage = InMemoryStorage()
    with pytest.raises(NotFound, match="^MINI is not loaded$"):
        read_company(storage, "MINI")

    storage.open().register_company(MINI)
    with pytest.raises(NotFound, match="^MINI is not loaded$"):
        read_company(storage, "MINI")


NOW = datetime(2026, 12, 21, 8, 0, tzinfo=UTC)
NO_LENS = "the projection has no lens, so it cannot be settled; set one with set_projection_reasoning"
ALL_CASES = ("bull", "base", "bear")
YEARS = range(2027, 2032)
ASSUMED = {
    "revenue": 1100.0, "gross_profit": 400.0, "operating_profit": 200.0, "net_income": 160.0, "free_cash_flow": 130.0,
    "diluted_shares": 100.0, "exit_multiple": 20.0, "dividend_per_share": 0.5,
}
UNITS = {"diluted_shares": "shares", "exit_multiple": "ratio", "dividend_per_share": "USD per share"}
REVENUE = {"source": "line_item", "name": "revenue", "period_type": "FY"}
MARGIN = {"name": "gross_margin", "label": "Gross margin", "unit": "percent", "base_value": 41.0}


def given_node(name, **fields):
    return {"name": name, "label": name.replace("_", " "), "unit": UNITS.get(name, "USD"), **fields}


def given_nodes(*changed):
    replaced = {each["name"]: each for each in (given_node("revenue", reported=REVENUE), *changed)}
    required = [replaced.pop(name, given_node(name)) for name in ASSUMED]
    return [*required, *replaced.values()]


def entries(years=YEARS, **assumed):
    return [{"node": name, "fiscal_year": year, "value": value} for name, value in assumed.items() for year in years]


def every_value(years=YEARS, **changed):
    return entries(years, **{**ASSUMED, **changed})


class Clock:
    def __init__(self):
        self.at = NOW

    def __call__(self):
        self.at += timedelta(minutes=1)
        return self.at


class Desk:
    def __init__(self, storage):
        self.storage = storage
        self.store = InMemoryProjectionStore()
        figures = FigureService(storage, store_figure_sources)
        self.service = ProjectionService(self.store, storage, figures, Clock(), FakeProseCheck())

    def save(self, nodes=None, *, base_fiscal_year=None, values=None):
        return self.service.save_projection_tree(
            company="mini", nodes=given_nodes() if nodes is None else nodes, base_fiscal_year=base_fiscal_year,
            values=values)

    def set(self, values, case="base"):
        return self.service.set_projection_values(company="mini", case=case, values=values)

    def refused(self, act):
        before = self.store.stored("MINI")
        with pytest.raises(ProjectionRefused) as refusal:
            act()
        assert self.store.stored("MINI") == before
        return list(refusal.value.reasons)

    def save_refused(self, nodes=None, **given):
        return self.refused(lambda: self.save(nodes, **given))

    def set_refused(self, values, case="base"):
        return self.refused(lambda: self.set(values, case))


@pytest.fixture
def desk():
    return Desk(collected())


def reason(desk):
    nodes = desk.service.read_projection(company="MINI")["nodes"]
    bases = {node["name"]: "A fact of the research." for node in nodes if node["kind"] == "assumption"}
    desk.service.set_projection_reasoning(company="MINI", lens="value", rationale=None, basis=bases)


def case_of(answer, case="base"):
    return next(each for each in answer["cases"] if each["case"] == case)


def lost_years(case, reasons):
    return f"the {case} case would lose its years: give the five values of every assumption for it in values ({reasons})"


def test_a_refused_tree_stores_nothing(desk):
    nodes = [each for each in given_nodes(given_node("gross_profit", formula="revenue * margin"))
             if each["name"] != "net_income"]

    assert desk.save_refused(nodes) == [
        "the tree has no node named net_income; add it as an assumption or with a formula",
        "the formula of gross_profit names margin, which is not a node of the tree",
    ]
    assert desk.store.stored("MINI") is None


def test_a_tree_without_values_is_saved_with_the_reported_base_year(desk):
    answer = desk.save(given_nodes(MARGIN))

    assert (answer["company"], answer["base_fiscal_year"], answer["state"]) == ("MINI", 2026, "proposed")
    assert answer["base_year"] == {"revenue": 1000.0, "gross_margin": 41.0}
    assert [each["valued"] for each in answer["cases"]] == [False] * 3
    assert desk.service.read_projection(company="MINI") == answer


def test_a_tree_and_three_cases_are_saved_in_one_call(desk):
    answer = desk.save(values={
        "bear": every_value(net_income=100.0), "bull": every_value(net_income=200), "base": every_value()})

    assert [(each["case"], each["valued"]) for each in answer["cases"]] == [(case, True) for case in ALL_CASES]
    assert [each["share_price"] for each in answer["cases"]] == [40.0, 32.0, 20.0]
    base = case_of(answer)
    assert base["values"]["net_income"] == [160.0] * 5
    assert [year["fiscal_year"] for year in base["years"]] == answer["fiscal_years"] == list(YEARS)
    assert base["years"][0]["figures"]["revenue_growth_pct"] == pytest.approx(10.0)
    assert base["dividends_per_share_total"] == 2.5
    assert (answer["price"], answer["price_as_of"]) == (50.0, "2026-12-18")
    assert desk.service.read_projection(company="MINI") == answer


def test_a_save_that_would_leave_a_case_without_years_is_refused(desk):
    desk.save(values={"bull": every_value(), "base": every_value()})
    added = "stores is a new assumption"

    assert desk.save_refused(given_nodes(given_node("stores"))) == [lost_years("bull", added), lost_years("base", added)]
    assert desk.save_refused(given_nodes(given_node("stores")), values={
        "bull": every_value(stores=5.0), "base": entries(stores=5.0)}) == [lost_years("base", added)]
    assert desk.save_refused(base_fiscal_year=2025, values={"bull": every_value(range(2026, 2031))}) == [
        lost_years("base", "the base year changes from FY2026 to FY2025")]


def test_a_removed_assumption_and_one_that_becomes_a_formula_are_named(desk):
    desk.save(given_nodes(given_node("stores")), values={"base": every_value(stores=5.0)})
    computed = given_nodes(given_node("gross_profit", formula="revenue / 2"))

    assert desk.save_refused(computed) == [
        lost_years("base", "gross_profit is no longer an assumption, stores is no longer an assumption")]
    kept = {name: value for name, value in ASSUMED.items() if name != "gross_profit"}
    answer = desk.save(computed, values={"base": entries(**kept)})
    assert set(case_of(answer)["values"]) == set(kept)
    assert case_of(answer)["years"][0]["figures"]["gross_profit"] == 550.0


def test_values_given_for_another_base_year_never_move_to_another_year(desk):
    desk.save(values={"base": every_value()})

    answer = desk.save(base_fiscal_year=2025, values={"base": every_value(range(2026, 2031), revenue=950.0)})

    assert answer["fiscal_years"] == [2026, 2027, 2028, 2029, 2030]
    assert answer["base_year"] == {"revenue": 900.0}
    assert case_of(answer)["values"]["revenue"] == [950.0] * 5


def test_a_formula_or_a_label_changes_without_giving_the_values_again(desk):
    nodes = given_nodes(given_node("margin"), given_node("gross_profit", formula="revenue * margin"))
    kept = {name: value for name, value in ASSUMED.items() if name != "gross_profit"}
    desk.save(nodes, values={"base": entries(**kept, margin=0.5)})

    answer = desk.save(given_nodes(
        given_node("margin", label="Margin"), given_node("gross_profit", formula="revenue * margin * 2")))

    assert case_of(answer)["years"][0]["figures"]["gross_profit"] == 1100.0


def test_saving_the_same_tree_again_changes_only_changed_at(desk):
    given = {"values": {"base": every_value()}}
    first = desk.save(**given)
    again = desk.save(**given)

    assert again["changed_at"] > first["changed_at"]
    assert {**again, "changed_at": first["changed_at"]} == first


def test_a_save_without_a_base_year_keeps_the_stored_one(desk):
    desk.save(base_fiscal_year=2025)
    desk.storage.open().replace_values("MINI", (*ANNUAL_VALUES, annual("revenue", 1100.0, 2027)))

    assert desk.save()["base_fiscal_year"] == 2025


def test_a_node_tracked_against_a_missing_figure_is_refused(desk):
    nodes = given_nodes(
        given_node("net_income", reported={"source": "kpi", "name": "profit", "period_type": "TTM"}),
        given_node("free_cash_flow", reported={"source": "projection", "name": "base/revenue", "period_type": "FY"}))

    assert desk.save_refused(nodes) == [
        "free_cash_flow is tracked against a projection figure; name a reported figure",
        "net_income is tracked against kpi/profit TTM, which MINI does not have",
    ]


def test_every_reason_that_can_be_known_is_listed_at_once():
    desk = Desk(collected(price=None, splits=[Split(date(2027, 6, 1), 2.0)]))
    nodes = given_nodes(given_node("net_income", formula="profit"),
                        given_node("free_cash_flow", reported={"source": "metric", "name": "cash", "period_type": "FY"}))

    assert desk.save_refused(nodes, values={"base": every_value([2032])}) == [
        "the formula of net_income names profit, which is not a node of the tree",
        NO_PRICE,
        SPLIT_REFUSAL,
        "FY2032 is not a projected year; use FY2027 to FY2031",
        "free_cash_flow is tracked against metric/cash FY, which MINI does not have",
    ]


def test_a_base_year_without_revenue_is_refused(desk):
    assert desk.save_refused(base_fiscal_year=2030) == [
        "MINI has no annual revenue for FY2030; use a fiscal year from FY2024 to FY2026"]
    without_revenue = Desk(collected(annual("net_income", 150.0)))
    assert "MINI has no annual revenue; collect it with collect_company" in without_revenue.save_refused()


def test_a_company_that_is_not_loaded_stores_no_tree():
    with pytest.raises(NotFound, match="^MINI is not loaded$"):
        Desk(InMemoryStorage()).save()


def test_an_unknown_unit_is_refused_before_the_company_is_locked_or_read():
    service = ProjectionService(None, None, None, None, None)
    nodes = [given_node("revenue", unit="euros"), given_node("net_income", unit="pounds")]
    allowed = "use one of USD, USD per share, percent, ratio, shares, days, count"

    with pytest.raises(ProjectionRefused) as refused:
        service.save_projection_tree(company="MINI", nodes=nodes, base_fiscal_year=None, values=None)

    assert refused.value.reasons == (
        f"revenue has the unit euros; {allowed}", f"net_income has the unit pounds; {allowed}")


def test_a_tree_of_more_than_60_nodes_is_refused_alone(desk):
    nodes = given_nodes(*(given_node(f"node_{place}") for place in range(52)))
    assert len(desk.save(nodes)["nodes"]) == 60

    assert desk.save_refused([*nodes, {"name": 7}]) == ["the tree has 61 nodes; a tree holds at most 60"]


def test_a_first_case_with_missing_values_names_each_assumption(desk):
    values = [*entries(range(2028, 2032), revenue=1100.0),
              *entries(**{name: value for name, value in ASSUMED.items() if name not in ("revenue", "net_income")})]

    assert desk.save_refused(values={"bear": values}) == [
        "revenue has no values in the bear case; give its five values",
        "net_income has no values in the bear case; give its five values",
    ]


def test_a_reason_every_case_gives_is_listed_once_and_another_names_its_case(desk):
    nodes = given_nodes(given_node("gross_profit", formula="prior(gross_profit) * 1.1"))
    kept = {name: value for name, value in ASSUMED.items() if name != "gross_profit"}

    assert desk.save_refused(nodes, values={
        "bull": entries(**kept), "bear": entries(**{**kept, "exit_multiple": 0.0})}) == [
        "prior(gross_profit) needs the base year's value of gross_profit, and the base holds none; "
        "link gross_profit to a reported figure or give it a base value",
        "bear case: exit_multiple must be above 0 and at most 1000 in FY2031",
    ]


MALFORMED_NODES = {
    "not_a_list": ({"name": "revenue"}, ["nodes is not a list; give one object for each node"]),
    "not_an_object": (["revenue"], ["node 1 is not an object; give it name, label, unit"]),
    "missing_keys": ([{"name": "revenue", "label": None}], ["revenue has no label", "revenue has no unit"]),
    "no_name": ([{"label": "Revenue", "unit": "USD"}], ["node 1 has no name"]),
    "unknown_key": ([given_node("revenue", kind="assumption")], [
        "revenue has the unknown key kind; use name, label, unit, formula, reported, better, base_value"]),
    "wrong_types": ([{"name": ["revenue"], "label": "", "unit": 3, "formula": 5, "better": {}, "base_value": "ten"}], [
        "the name of node 1 is not text", "the label of node 1 is not text", "the unit of node 1 is not text",
        "the formula of node 1 is not text", "the better of node 1 is not text",
        "the base_value of node 1 is not a finite number"]),
    "unstorable_text": ([given_node("revenue", label="a\x00b", formula="\ud800")], [
        "the label of revenue is not text", "the formula of revenue is not text"]),
    "infinite_base_value": ([given_node("revenue", base_value=float("inf"))], [
        "the base_value of revenue is not a finite number"]),
    "enormous_base_value": ([given_node("revenue", base_value=10 ** 400)], [
        "the base_value of revenue is not a finite number"]),
    "truth_as_a_number": ([given_node("revenue", base_value=True)], [
        "the base_value of revenue is not a finite number"]),
    "reported_not_an_object": ([given_node("revenue", reported="revenue")], [
        "the reported figure of revenue is not an object; give it source, name, period_type"]),
    "reported_choices": ([given_node("revenue", reported={"source": "mood", "name": "revenue", "period_type": "M"})], [
        "the reported figure of revenue has the source mood; use one of line_item, metric, breakdown, text_figure, kpi",
        "the reported figure of revenue has the period_type M; use one of FY, Q, TTM"]),
    "reported_missing": ([given_node("revenue", reported={"source": "metric"})], [
        "the reported figure of revenue has no name", "the reported figure of revenue has no period_type"]),
}


@pytest.mark.parametrize("fault", sorted(MALFORMED_NODES))
def test_malformed_nodes_are_refused_with_every_reason(desk, fault):
    nodes, reasons = MALFORMED_NODES[fault]
    assert desk.save_refused(nodes) == reasons


ENTRY = {"node": "revenue", "fiscal_year": 2027, "value": 1.0}
MALFORMED_VALUES = {
    "not_an_object": ([ENTRY], ["values is not an object; give a list of entries for each case"]),
    "unknown_case": ({"best": []}, ["best is not a case; use one of bull, base, bear"]),
    "unprintable_case": ({"\ud800": []}, ["? is not a case; use one of bull, base, bear"]),
    "entries_not_a_list": ({"base": ENTRY}, ["the values of the base case are not a list; give one entry for each value"]),
    "entry_not_an_object": ({"base": [1.0]}, [
        "value 1 of the base case is not an object; give it node, fiscal_year, value"]),
    "entry_keys": ({"base": [{"node": "revenue", "year": 2027, "value": 1.0}]}, [
        "value 1 of the base case has no fiscal_year",
        "value 1 of the base case has the unknown key year; use node, fiscal_year, value"]),
    "entry_types": ({"base": [ENTRY, {"node": 3, "fiscal_year": 2027.5, "value": float("nan")}]}, [
        "the node of value 2 of the base case is not text",
        "the fiscal_year of value 2 of the base case is not a whole number",
        "the value of value 2 of the base case is not a finite number"]),
    "given_twice": ({"base": [ENTRY, {**ENTRY, "value": 2.0}, ENTRY], "bear": [ENTRY]}, [
        "revenue is given more than once for FY2027 in the base case; give one value"]),
}


@pytest.mark.parametrize("fault", sorted(MALFORMED_VALUES))
def test_malformed_values_are_refused_with_every_reason(desk, fault):
    values, reasons = MALFORMED_VALUES[fault]
    assert desk.save_refused(values=values) == reasons


def test_a_base_year_that_is_no_whole_number_is_refused_with_the_other_faults(desk):
    assert desk.save_refused(["revenue"], base_fiscal_year="2026", values={"best": []}) == [
        "best is not a case; use one of bull, base, bear",
        "node 1 is not an object; give it name, label, unit",
        "base_fiscal_year is not a whole number",
    ]


@pytest.fixture
def valued(desk):
    desk.save(values={case: every_value() for case in ALL_CASES})
    return desk


def test_changing_a_value_recalculates_the_case(valued):
    before = valued.service.read_projection(company="MINI")

    after = valued.set(entries([2031], net_income=200.0))

    assert case_of(after)["values"]["net_income"] == [160.0, 160.0, 160.0, 160.0, 200.0]
    assert (case_of(before)["share_price"], case_of(after)["share_price"]) == (32.0, 40.0)
    assert case_of(after)["yearly_return_pct"] > case_of(before)["yearly_return_pct"]
    assert after["changed_at"] > before["changed_at"]
    assert [case_of(after, case) for case in ("bull", "bear")] == [case_of(before, case) for case in ("bull", "bear")]
    assert valued.service.read_projection(company="MINI") == after


def test_a_value_for_a_year_in_the_middle_changes_only_that_year(valued):
    after = valued.set(entries([2029], revenue=1500.0))

    assert case_of(after)["values"]["revenue"] == [1100.0, 1100.0, 1500.0, 1100.0, 1100.0]


def test_a_value_for_a_computed_node_or_a_year_outside_is_refused(desk):
    kept = {name: value for name, value in ASSUMED.items() if name != "gross_profit"}
    desk.save(given_nodes(given_node("gross_profit", formula="revenue / 2")), values={"base": entries(**kept)})

    assert desk.set_refused(entries([2027], gross_profit=5.0, stores=3.0)) == [
        "gross_profit is computed by a formula; set the assumptions it depends on instead",
        "stores is not a node of the tree",
    ]
    assert desk.set_refused([*entries([2026, 2040], revenue=5.0), *entries([2040], net_income=5.0)]) == [
        "FY2026 is not a projected year; use FY2027 to FY2031",
        "FY2040 is not a projected year; use FY2027 to FY2031",
    ]


def test_one_entry_is_enough_once_a_case_has_values(desk):
    desk.save()
    assert desk.set_refused(entries([2027], **ASSUMED)) == [
        f"{name} has no values in the base case; give its five values" for name in ASSUMED]

    desk.set(every_value())

    assert case_of(desk.set(entries([2027], revenue=1200.0)))["values"]["revenue"] == [1200.0, *[1100.0] * 4]


def test_every_write_recalculates_all_cases_on_one_price(valued):
    store = valued.storage.open()
    store.set_price("MINI", date(2026, 12, 21), 25.0, "test")
    store.replace_values("MINI", (*ANNUAL_VALUES, annual("revenue", 1050.0)))
    before = valued.service.read_projection(company="MINI")

    after = valued.set(entries([2027], net_income=150.0), "bear")

    assert (before["price"], after["price"], after["price_as_of"]) == (50.0, 25.0, "2026-12-21")
    assert case_of(after, "bull")["yearly_return_pct"] == case_of(after, "bear")["yearly_return_pct"]
    assert case_of(after, "bull")["yearly_return_pct"] > case_of(before, "bull")["yearly_return_pct"]


def test_setting_a_value_leaves_every_node_as_it_was_saved(desk):
    nodes = given_nodes(MARGIN, given_node("diluted_shares", better="lower"))
    saved = desk.save(nodes, values={"base": every_value(gross_margin=41.0)})

    assert desk.set(entries([2027], revenue=1200.0))["nodes"] == saved["nodes"]
    kept = {node["name"]: node for node in saved["nodes"]}
    assert (kept["revenue"]["reported"], kept["gross_margin"]["base_value"]) == (REVENUE, 41.0)
    assert kept["diluted_shares"]["better"] == "lower"


def test_a_refused_value_in_one_of_several_cases_names_the_case(valued):
    assert valued.set_refused(entries([2028], diluted_shares=0.0)) == [
        "base case: diluted_shares must be above zero in FY2028"]


def test_a_share_split_and_a_year_outside_are_refused_together(valued):
    store = valued.storage.open()
    store.replace_splits("MINI", [Split(date(2027, 6, 1), 2.0)])
    assert valued.set_refused(entries([2032], revenue=1.0)) == [
        SPLIT_REFUSAL, "FY2032 is not a projected year; use FY2027 to FY2031"]


def test_an_unknown_case_is_refused_before_anything_else(desk):
    assert desk.set_refused("nothing", "best") == ["best is not a case; use one of bull, base, bear"]
    assert desk.set_refused("nothing") == ["the values of the base case are not a list; give one entry for each value"]


def test_values_without_a_projection_are_refused(desk):
    with pytest.raises(NoProjection, match="^MINI has no projection$"):
        desk.set(every_value())


def test_settling_without_a_lens_is_refused(valued):
    valued.service.set_projection_reasoning(
        company="MINI", lens=None, rationale=None, basis=dict.fromkeys(ASSUMED, "A fact."))

    assert valued.refused(lambda: valued.service.settle_projection(company="MINI")) == [NO_LENS]


def test_settling_names_each_assumption_without_a_basis(valued):
    valued.service.set_projection_reasoning(company="MINI", lens="value", rationale=None, basis={"revenue": "A fact."})

    assert valued.refused(lambda: valued.service.settle_projection(company="MINI")) == [
        f"{name} has no basis, so the projection cannot be settled; write one with set_projection_reasoning"
        for name in ASSUMED if name != "revenue"]


def test_settling_stamps_the_date(valued):
    reason(valued)

    settled = valued.service.settle_projection(company="MINI")

    assert settled["settled_at"] == valued.store.stored("MINI").settled_at.isoformat()


def test_settling_then_changing_reads_changed_since_settled(valued):
    reason(valued)
    settled = valued.service.settle_projection(company="mini")
    assert (settled["state"], settled["settled_at"]) == ("settled", valued.store.stored("MINI").settled_at.isoformat())
    assert valued.service.read_projection(company="MINI") == settled

    changed = valued.set(entries([2027], revenue=1200.0))
    assert (changed["state"], changed["settled_at"]) == ("changed_since_settled", settled["settled_at"])
    assert valued.service.settle_projection(company="MINI")["state"] == "settled"
    assert valued.save()["state"] == "changed_since_settled"


def test_a_case_without_values_cannot_be_settled(desk):
    desk.save(values={"base": every_value()})

    reason(desk)

    assert desk.refused(lambda: desk.service.settle_projection(company="MINI")) == [
        f"the {case} case has no values, so the projection cannot be settled; set them with set_projection_values"
        for case in ("bull", "bear")]


def test_a_saved_tree_keeps_the_reasoning_of_the_assumptions_that_remain(valued):
    reason(valued)
    nodes = given_nodes(given_node("gross_profit", formula="revenue / 2"))

    assumed = [each for each in every_value() if each["node"] != "gross_profit"]
    answer = valued.save(nodes, values={case: assumed for case in ALL_CASES})

    bases = {node["name"]: node["basis"] for node in answer["nodes"]}
    assert (answer["lens"], bases["gross_profit"], bases["revenue"]) == ("value", None, "A fact of the research.")


def test_reading_lists_the_three_cases_in_order(desk):
    desk.save(values={"bear": every_value()})

    answer = desk.service.read_projection(company="MINI")

    assert [(each["case"], each["valued"]) for each in answer["cases"]] == [
        ("bull", False), ("base", False), ("bear", True)]
    assert case_of(answer, "bull") == {
        "case": "bull", "valued": False, "values": {}, "years": [], "share_price": None, "yearly_return_pct": None,
        "dividends_per_share_total": None}


def test_reading_describes_each_node_and_derived_figure(desk):
    desk.save(given_nodes(MARGIN, given_node("gross_profit", formula="revenue * gross_margin / 100 + prior(revenue)")))

    answer = desk.service.read_projection(company="MINI")
    nodes = {node["name"]: node for node in answer["nodes"]}

    assert nodes["revenue"] == {
        "name": "revenue", "label": "revenue", "unit": "USD", "kind": "assumption", "formula": None, "inputs": [],
        "better": "higher", "reported": REVENUE, "base_value": None, "basis": None}
    assert (nodes["gross_profit"]["kind"], nodes["gross_profit"]["inputs"]) == ("computed", ["revenue", "gross_margin"])
    assert answer["derived"][0] == {"name": "gross_margin_pct", "label": "Gross margin", "unit": "percent"}
    assert [each["name"] for each in answer["derived"]] == list(DERIVED_FIGURES)


def test_reading_warns_of_cases_out_of_order_and_of_a_loss(desk):
    answer = desk.save(values={
        "bull": every_value(), "base": every_value(net_income=-10.0), "bear": every_value(net_income=300.0)})

    assert answer["warnings"] == [
        "the bear case ends FY2031 at a higher share price than the bull case",
        "the base case ends FY2031 with a loss, so it has no share price and no yearly return"]


def test_a_refresh_changes_nothing_in_a_projection_with_values(valued):
    before = valued.service.read_projection(company="MINI")
    store = valued.storage.open()
    store.replace_values("MINI", (*ANNUAL_VALUES[:2], annual("revenue", 1.0), annual("revenue", 2.0, 2027)))
    store.set_price("MINI", date(2027, 12, 21), 25.0, "test")

    assert valued.service.read_projection(company="MINI") == before


@pytest.mark.parametrize("operation", ["settle_projection", "read_projection"])
def test_a_company_without_a_projection_is_named(desk, operation):
    with pytest.raises(NoProjection, match="^MINI has no projection$"):
        getattr(desk.service, operation)(company="MINI")

import sqlite3
from contextlib import closing
from datetime import date, datetime

import pytest

from fakes import InMemoryStorage
from research_data.domain.records import (
    Breakdown,
    BreakdownFigure,
    BreakdownMember,
    CheckResult,
    CollectedCompany,
    Company,
    Fact,
    FiledRow,
    Filing,
    InsiderTransaction,
    LineItemMapping,
    LineItemValue,
    MetricValue,
    NotReportedDeclaration,
    Period,
    PriceQuote,
    ProjectionAssumptions,
    ProjectionBase,
    ProjectionCase,
    ProjectionYear,
    SavedDocument,
    SegmentFigure,
    Split,
    TextFigure,
)
from research_data.store.sqlite_storage import SqliteStorage
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.collect_company import collect_company
from research_data.usecases.ports import Store

COLLECTED_AT = datetime(2026, 11, 19, 9, 30)
FISCAL_YEAR = Period(date(2025, 6, 1), date(2026, 5, 31))


@pytest.fixture(params=["sqlite", "in-memory"])
def store(request, tmp_path):
    opened = SqliteStore(tmp_path / "NKE.sqlite") if request.param == "sqlite" else InMemoryStorage().open("NKE")
    yield opened
    opened.close()


def company(ticker):
    return Company(ticker, "0000320187", f"{ticker} Inc", "--05-31")


def fy_value(line_item, fiscal_year, value, *, status="resolved"):
    return LineItemValue(line_item, "FY", fiscal_year, None, date(fiscal_year, 5, 31), value, status, None, "")


def filed(accession, filed_on):
    return Filing(accession, "10-K", filed_on, date(2026, 5, 31), "doc.htm", "")


def a_filed_row_of(statement, position, start, *, value=1.0):
    return FiledRow(statement, position, 1, f"mini:Concept{position}", f"Label {position}", position == 1,
                    Period(start, date(2026, 5, 31)), value, position == 2, "USD" if position == 1 else None)


def a_value_of_every_kind():
    quarter = LineItemValue("revenue", "Q", 2026, 3, date(2026, 2, 28), 5.0, "resolved", "us-gaap:Revenues", "")
    ttm = LineItemValue("net_income", "TTM", 2026, 3, date(2026, 2, 28), None, "unmapped", None, "no source")
    cover_quarter = LineItemValue("shares_outstanding", "Q", 2026, 3, date(2026, 2, 28), 1.5e9, "resolved", None, "")
    return [
        fy_value("total_assets", 2026, 2.0), fy_value("revenue", 2026, 1.0), fy_value("revenue", 2025, 0.5),
        fy_value("cfo", 2026, 3.0), fy_value("shares_outstanding", 2026, 1.4e9),
        fy_value("net_income", 2026, None, status="mismatch"), quarter, ttm, cover_quarter,
    ]


def segments_breakdown(start, end, *names):
    members = tuple(BreakdownMember(name, (f"nke:{name}Member",)) for name in names)
    return Breakdown("segments", "revenue", members, start, end)


def test_companies_come_back_with_their_role_and_collection_time_by_ticker(store):
    store.upsert_company(company("NKE"), "subject", COLLECTED_AT)
    store.upsert_company(company("LULU"), "peer", datetime(2026, 11, 20, 8, 0))
    assert store.companies() == [
        CollectedCompany(company("LULU"), "peer", datetime(2026, 11, 20, 8, 0)),
        CollectedCompany(company("NKE"), "subject", COLLECTED_AT)]


def test_upserting_a_company_again_updates_it(store):
    store.upsert_company(company("NKE"), "peer", COLLECTED_AT)
    renamed = Company("NKE", "0000320187", "Nike Renamed", "--05-31")
    store.upsert_company(renamed, "subject", datetime(2026, 12, 1, 8, 0))
    assert store.companies() == [CollectedCompany(renamed, "subject", datetime(2026, 12, 1, 8, 0))]


def test_filings_replace_only_their_ticker_and_come_back_by_filing_date_then_accession(store):
    later, earlier = filed("acc-b", date(2026, 7, 1)), filed("acc-z", date(2025, 7, 1))
    store.replace_filings("NKE", [later, earlier])
    store.replace_filings("LULU", [filed("acc-l", date(2026, 3, 1))])
    store.replace_filings("NKE", [later, earlier, filed("acc-a", date(2026, 7, 1))])
    assert [f.accession for f in store.filings("NKE")] == ["acc-z", "acc-a", "acc-b"]
    assert [f.accession for f in store.filings("LULU")] == ["acc-l"]


def test_filings_keep_what_was_written_including_a_missing_period_end(store):
    written = [
        Filing("acc-q", "10-Q", date(2026, 4, 1), date(2026, 2, 28), "q.htm", "2.02"),
        Filing("acc-8k", "8-K", date(2026, 6, 1), None, "e.htm", "5.02,9.01"),
    ]
    store.replace_filings("NKE", written)
    assert store.filings("NKE") == written


def test_line_item_values_come_back_statement_by_statement_then_quarters_without_cover_page_years(store):
    store.replace_values("NKE", a_value_of_every_kind())
    store.replace_values("LULU", [fy_value("revenue", 2026, 9.0)])
    assert [(v.line_item, v.period_type, v.fiscal_year, v.fiscal_quarter) for v in store.line_item_values("NKE")] == [
        ("revenue", "FY", 2025, None), ("net_income", "FY", 2026, None), ("revenue", "FY", 2026, None),
        ("total_assets", "FY", 2026, None), ("cfo", "FY", 2026, None),
        ("revenue", "Q", 2026, 3), ("shares_outstanding", "Q", 2026, 3), ("net_income", "TTM", 2026, 3)]


def test_line_item_values_come_back_as_the_records_that_were_written(store):
    written = a_value_of_every_kind()
    store.replace_values("NKE", written)
    cover_page_year = fy_value("shares_outstanding", 2026, 1.4e9)
    assert sorted(store.line_item_values("NKE"), key=repr) == sorted(
        [value for value in written if value != cover_page_year], key=repr)


def test_line_item_values_can_be_limited_to_one_fiscal_year(store):
    store.replace_values("NKE", a_value_of_every_kind())
    assert [(v.line_item, v.fiscal_year) for v in store.line_item_values("NKE", 2025)] == [("revenue", 2025)]
    assert [v.line_item for v in store.line_item_values("NKE", 2026)] == [
        "net_income", "revenue", "total_assets", "cfo", "revenue", "shares_outstanding", "net_income"]


def test_replacing_values_replaces_the_previous_values_of_that_ticker_only(store):
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0)])
    store.replace_values("LULU", [fy_value("revenue", 2026, 9.0)])
    store.replace_values("NKE", [fy_value("net_income", 2026, 2.0)])
    assert [(v.line_item, v.value) for v in store.line_item_values("NKE")] == [("net_income", 2.0)]
    assert [(v.line_item, v.value) for v in store.line_item_values("LULU")] == [("revenue", 9.0)]


def test_a_missing_value_comes_back_missing_not_zero(store):
    store.replace_values("NKE", [fy_value("operating_income", 2026, None, status="unmapped")])
    assert [v.value for v in store.line_item_values("NKE")] == [None]


def test_metrics_come_back_as_the_records_that_were_written_by_year_quarter_period_and_metric(store):
    written = [
        MetricValue("net_debt", "FY", 2026, None, -3.0, ("long_term_debt", "cash"), ("current_debt",)),
        MetricValue("gross_margin_pct", "TTM", 2026, 3, 44.5, ("gross_profit", "revenue")),
        MetricValue("gross_margin_pct", "Q", 2026, 3, None, ()),
    ]
    store.replace_metrics("NKE", written)
    store.replace_metrics("LULU", [MetricValue("net_debt", "FY", 2026, None, 1.0, ())])
    assert store.metrics("NKE") == [written[0], written[2], written[1]]
    store.replace_metrics("NKE", written[:1])
    assert store.metrics("NKE") == written[:1]


def test_filed_rows_come_back_as_the_records_that_were_written_by_position(store):
    written = [a_filed_row_of("income", 2, date(2025, 6, 1)), a_filed_row_of("income", 1, date(2025, 6, 1)),
               a_filed_row_of("balance", 1, None)]
    store.replace_filed_rows("NKE", 2026, "acc-k", written)
    store.replace_filed_rows("NKE", 2026, "acc-q", [a_filed_row_of("income", 1, date(2026, 3, 1), value=9.0)])
    assert store.filed_rows("NKE", "acc-k", "income") == [written[1], written[0]]
    assert store.filed_rows("NKE", "acc-k", "balance") == [written[2]]
    assert store.filed_rows("NKE", "acc-q", "balance") == []
    assert store.filed_rows("LULU", "acc-k", "income") == []


def test_replacing_filed_rows_keeps_the_other_accessions_of_the_ticker(store):
    store.replace_filed_rows("NKE", 2026, "acc-a", [a_filed_row_of("income", 1, None)])
    store.replace_filed_rows("NKE", 2026, "acc-b", [a_filed_row_of("income", 1, None, value=2.0)])
    store.replace_filed_rows("NKE", 2026, "acc-a", [a_filed_row_of("income", 1, None, value=3.0)])
    assert [r.value for r in store.filed_rows("NKE", "acc-a", "income")] == [3.0]
    assert [r.value for r in store.filed_rows("NKE", "acc-b", "income")] == [2.0]


def test_filed_rows_by_accession_hold_one_statement_of_one_year_and_period(store):
    first_year = a_filed_row_of("income", 1, date(2025, 6, 1))
    second_position = a_filed_row_of("income", 2, date(2025, 6, 1))
    nine_months = a_filed_row_of("income", 1, date(2025, 9, 1), value=4.0)
    other_period = FiledRow("income", 1, 1, "mini:Concept1", "Label 1", False,
                            Period(date(2024, 6, 1), date(2025, 5, 31)), 7.0)
    store.replace_filed_rows("NKE", 2026, "acc-b", [second_position, first_year, other_period])
    store.replace_filed_rows("NKE", 2026, "acc-a", [nine_months])
    store.replace_filed_rows("NKE", 2025, "acc-old", [first_year])
    store.replace_filed_rows("NKE", 2026, "acc-bs", [a_filed_row_of("balance", 1, None)])
    by_accession = store.filed_rows_by_accession("NKE", "income", 2026, date(2026, 5, 31))
    assert by_accession == {"acc-a": [nine_months], "acc-b": [first_year, second_position]}
    assert list(by_accession) == ["acc-a", "acc-b"]
    assert store.filed_rows_by_accession("NKE", "income", 2027, date(2026, 5, 31)) == {}
    assert store.filed_rows_by_accession("LULU", "income", 2026, date(2026, 5, 31)) == {}


def test_a_filed_row_keeps_its_unit_and_its_negation(store):
    per_share = FiledRow("income", 1, 1, "us-gaap:EarningsPerShareDiluted", "Diluted", False,
                         FISCAL_YEAR, 2.17, True, "USD/shares")
    store.replace_filed_rows("NKE", 2026, "acc-1", [per_share])
    assert store.filed_rows("NKE", "acc-1", "income") == [per_share]


def test_labels_are_the_latest_fiscal_year_label_of_each_concept(store):
    old = FiledRow("income", 1, 0, "us-gaap:Revenues", "Sales", False, Period(date(2024, 6, 1), date(2025, 5, 31)), 1.0)
    new = FiledRow("income", 1, 0, "us-gaap:Revenues", "Revenues", False, FISCAL_YEAR, 2.0)
    other = FiledRow("balance", 2, 0, "us-gaap:Assets", "Total assets", True, Period(None, date(2026, 5, 31)), 3.0)
    store.replace_filed_rows("NKE", 2026, "acc-a", [new, other])
    store.replace_filed_rows("NKE", 2025, "acc-z", [old])
    store.replace_filed_rows("LULU", 2026, "acc-l", [FiledRow(
        "income", 1, 0, "us-gaap:Revenues", "Net revenue", False, Period(None, date(2026, 5, 31)), 1.0)])
    assert store.labels("NKE") == {"us-gaap:Revenues": "Revenues", "us-gaap:Assets": "Total assets"}
    assert store.labels("MISSING") == {}


def test_calculation_parents_are_kept_per_accession_and_statement_and_replaced_per_accession(store):
    store.replace_calculation_parents("NKE", "acc-old", {"balance": {"cash": "current"}})
    store.replace_calculation_parents("NKE", "acc-new", {"balance": {"cash": "current", "current": "assets"},
                                                         "income": {"cost": "expenses"}})
    assert store.calculation_parents("NKE", "acc-new", "balance") == {"cash": "current", "current": "assets"}
    assert store.calculation_parents("NKE", "acc-new", "income") == {"cost": "expenses"}
    store.replace_calculation_parents("NKE", "acc-new", {"balance": {"cash": "other"}})
    assert store.calculation_parents("NKE", "acc-new", "balance") == {"cash": "other"}
    assert store.calculation_parents("NKE", "acc-new", "income") == {}
    assert store.calculation_parents("NKE", "acc-old", "balance") == {"cash": "current"}
    assert store.calculation_parents("LULU", "acc-old", "balance") == {}


def test_pruning_drops_the_other_accessions_of_that_ticker_only(store):
    for ticker in ("NKE", "LULU"):
        for accession in ("acc-old", "acc-new"):
            store.replace_filed_rows(ticker, 2026, accession, [a_filed_row_of("income", 1, None)])
            store.replace_calculation_parents(ticker, accession, {"balance": {"cash": "current"}})
    store.prune_filed("NKE", {"acc-new"})
    assert store.filed_rows("NKE", "acc-old", "income") == []
    assert store.calculation_parents("NKE", "acc-old", "balance") == {}
    assert len(store.filed_rows("NKE", "acc-new", "income")) == 1
    assert store.calculation_parents("NKE", "acc-new", "balance") == {"cash": "current"}
    assert len(store.filed_rows("LULU", "acc-old", "income")) == 1
    assert store.calculation_parents("LULU", "acc-old", "balance") == {"cash": "current"}


def mapping(expression, *, year_from=None, year_to=None, line_item="revenue"):
    return LineItemMapping(line_item, expression, year_from, year_to, "agent")


def test_replacing_a_line_items_mappings_stores_the_list_given(store):
    early, late = mapping("early", year_to=2019), mapping("late", year_from=2020)
    store.replace_mappings("NKE", "revenue", [early, late])
    assert store.mappings("NKE") == [early, late]
    store.replace_mappings("NKE", "revenue", [
        early, mapping("late", year_from=2020, year_to=2021), mapping("late", year_from=2025),
        mapping("new", year_from=2022, year_to=2024)])
    assert [(m.expression, m.fiscal_year_from, m.fiscal_year_to) for m in store.mappings("NKE")] == [
        ("early", None, 2019), ("late", 2020, 2021), ("late", 2025, None), ("new", 2022, 2024)]


def test_replacing_with_an_empty_list_removes_the_line_items_mappings(store):
    store.replace_mappings("NKE", "revenue", [mapping("old", year_from=2020, year_to=2022)])
    store.replace_mappings("NKE", "revenue", [])
    assert store.mappings("NKE") == []


def test_replacing_mappings_leaves_other_line_items_and_tickers_alone(store):
    store.replace_mappings("NKE", "revenue", [mapping("a")])
    store.replace_mappings("NKE", "net_income", [mapping("b", line_item="net_income")])
    store.replace_mappings("LULU", "revenue", [mapping("c")])
    store.replace_mappings("NKE", "revenue", [mapping("d")])
    assert [m.expression for m in store.mappings("NKE")] == ["b", "d"]
    assert [m.expression for m in store.mappings("LULU")] == ["c"]


def test_the_last_mapping_given_is_stored_anew_after_the_ones_kept(store):
    same = mapping("same", year_to=2019)
    store.replace_mappings("NKE", "revenue", [same])
    store.replace_mappings("NKE", "net_income", [mapping("b", line_item="net_income")])
    store.replace_mappings("NKE", "revenue", [same])
    assert [m.expression for m in store.mappings("NKE")] == ["b", "same"]


def test_mappings_kept_by_a_replace_stay_before_the_ones_it_adds(store):
    early, old = mapping("early", year_to=2019), mapping("old", year_from=2020, year_to=2022)
    store.replace_mappings("NKE", "revenue", [early, old])
    store.replace_mappings("NKE", "net_income", [mapping("b", line_item="net_income")])
    store.replace_mappings("NKE", "revenue", [
        early, mapping("old", year_from=2020, year_to=2020), mapping("new", year_from=2021, year_to=2022)])
    assert [m.expression for m in store.mappings("NKE")] == ["early", "b", "old", "new"]


def test_mappings_survive_a_replace_of_values(store):
    mapping = LineItemMapping("operating_income", "us-gaap:OperatingIncomeLoss", None, None, "agent")
    store.replace_mappings("NKE", "operating_income", [mapping])
    store.replace_values("NKE", [])
    assert store.mappings("NKE") == [mapping]


def test_declarations_come_back_in_the_order_made_and_the_same_one_is_stored_once(store):
    every_year = NotReportedDeclaration("research_development", None, None)
    from_2024 = NotReportedDeclaration("research_development", 2024, None)
    for declaration in (every_year, from_2024, every_year, from_2024):
        store.add_declaration("NKE", declaration)
    store.add_declaration("LULU", NotReportedDeclaration("capex", 2020, 2022))
    assert store.declarations("NKE") == [every_year, from_2024]
    assert store.declarations("LULU") == [NotReportedDeclaration("capex", 2020, 2022)]


def test_a_breakdown_round_trips_with_its_members_in_order(store):
    breakdown = Breakdown("segments", "revenue", (
        BreakdownMember("NIKE Brand", ("nke:NikeBrandMember",)),
        BreakdownMember("Converse", ("nke:ConverseMember", "srt:ReportableSegmentsMember"))), 2024, None)
    store.replace_breakdowns("NKE", "segments", [breakdown])
    assert store.breakdowns("NKE") == [breakdown]


def test_replacing_a_breakdown_keeps_the_untouched_pieces_before_the_new_ones(store):
    store.replace_breakdowns("NKE", "segments", [segments_breakdown(None, None, "Old")])
    store.replace_breakdowns("NKE", "segments", [
        segments_breakdown(None, 2021, "Old"), segments_breakdown(2025, None, "Old"),
        segments_breakdown(2022, 2024, "New")])
    assert [(b.members[0].name, b.fiscal_year_from, b.fiscal_year_to) for b in store.breakdowns("NKE")] == [
        ("Old", None, 2021), ("Old", 2025, None), ("New", 2022, 2024)]


def test_the_last_breakdown_given_is_stored_anew_after_the_ones_kept(store):
    regions = Breakdown("regions", "revenue", (BreakdownMember("Europe", ("nke:EuropeMember",)),), None, None)
    same = segments_breakdown(None, 2019, "Same")
    store.replace_breakdowns("NKE", "segments", [same])
    store.replace_breakdowns("NKE", "regions", [regions])
    store.replace_breakdowns("NKE", "segments", [same])
    assert store.breakdowns("NKE") == [regions, same]


def test_replacing_breakdowns_leaves_other_names_and_tickers_alone(store):
    regions = Breakdown("regions", "revenue", (BreakdownMember("Europe", ("nke:EuropeMember",)),), None, None)
    store.replace_breakdowns("NKE", "regions", [regions])
    store.replace_breakdowns("LULU", "segments", [segments_breakdown(None, None, "Lulu")])
    store.replace_breakdowns("NKE", "segments", [segments_breakdown(None, None, "Old")])
    store.replace_breakdowns("NKE", "segments", [segments_breakdown(None, None, "New")])
    assert store.breakdowns("NKE") == [regions, segments_breakdown(None, None, "New")]
    assert store.breakdowns("LULU") == [segments_breakdown(None, None, "Lulu")]


def test_breakdown_figures_come_back_by_breakdown_then_year_then_position_and_are_replaced(store):
    written = [
        BreakdownFigure("segments", "Converse", 1, 2026, date(2026, 5, 31), 1_174e6, 2.5, None),
        BreakdownFigure("segments", "NIKE Brand", 0, 2026, date(2026, 5, 31), 45_222e6, 97.5, 1.2),
        BreakdownFigure("segments", "NIKE Brand", 0, 2025, date(2025, 5, 31), None, None, None),
    ]
    store.replace_breakdown_figures("NKE", written)
    store.replace_breakdown_figures("LULU", [written[0]])
    assert store.breakdown_figures("NKE") == [written[2], written[1], written[0]]
    store.replace_breakdown_figures("NKE", [written[1]])
    assert store.breakdown_figures("NKE") == [written[1]]
    assert store.breakdown_figures("LULU") == [written[0]]


def test_insider_transactions_come_back_by_date_and_are_replaced_per_ticker(store):
    written = [
        InsiderTransaction("B Smith", "CFO", date(2026, 2, 3), "S", "disposed", 200.0, None, False, "acc-2", "4"),
        InsiderTransaction("A Jones", "CEO", date(2026, 1, 2), "P", "acquired", 10.0, 5.0, True, "acc-1", "4"),
    ]
    store.replace_insider_transactions("NKE", written)
    store.replace_insider_transactions("LULU", [written[0]])
    assert store.insider_transactions("NKE") == [written[1], written[0]]
    store.replace_insider_transactions("NKE", [])
    assert store.insider_transactions("NKE") == []
    assert store.insider_transactions("LULU") == [written[0]]


def test_insider_transactions_that_differ_only_in_price_come_back_cheapest_first(store):
    def sale(price):
        return InsiderTransaction("A B", "CEO", date(2026, 1, 2), "S", "disposed", 10.0, price, True, "acc-1", "4")

    store.replace_insider_transactions("NKE", [sale(7.0), sale(None), sale(5.0)])
    assert [t.price for t in store.insider_transactions("NKE")] == [None, 5.0, 7.0]


def test_text_figures_of_every_ticker_come_back_by_ticker_name_and_period(store):
    web = TextFigure("guidance", "FY2027", 1.5e9, "USD", "tickers/NKE/.raw/web/call.md", None, "ab" * 32,
                     "https://investor.example.com/call", "2026-11-19T09:30:00")
    quoted = TextFigure("buyback", "FY2026", 2e9, "USD", "tickers/NKE/.raw/q4.md", "a passage of the text", "cd" * 32)
    store.add_text_figure("NKE", web)
    store.add_text_figure("LULU", quoted)
    assert store.text_figures() == [quoted, web]


def test_a_text_figure_of_the_same_name_and_period_replaces_the_earlier_one(store):
    store.add_text_figure("NKE", TextFigure("store_count", "FY2026", 100.0, "count", "doc.htm", "100", "sha-100"))
    newer = TextFigure("store_count", "FY2026", 110.0, "count", "doc.htm", None, "sha-110")
    older_year = TextFigure("store_count", "FY2025", 90.0, "count", "doc.htm", "90", "sha-90")
    store.add_text_figure("NKE", newer)
    store.add_text_figure("NKE", older_year)
    assert store.text_figures() == [older_year, newer]


def test_documents_at_a_path_come_back_as_the_saved_documents_by_ticker(store):
    store.add_document("NKE", "web", "", None, "tickers/NKE/.raw/call.md",
                       url="https://investor.example.com/call", saved_at=COLLECTED_AT)
    store.add_document("LULU", "press_release", "acc-1", date(2026, 5, 31), "tickers/NKE/.raw/call.md")
    store.add_document("NKE", "press_release", "acc-2", date(2026, 5, 31), "tickers/NKE/.raw/other.md")
    assert store.documents_at("tickers/NKE/.raw/call.md") == [
        SavedDocument("press_release", None, None),
        SavedDocument("web", "https://investor.example.com/call", COLLECTED_AT)]
    assert store.documents_at("tickers/NKE/.raw/missing.md") == []


def test_a_document_saved_again_at_the_same_path_replaces_the_earlier_one(store):
    store.add_document("NKE", "10-K", "acc-1", date(2026, 5, 31), "a.htm")
    store.add_document("NKE", "10-Q", "acc-2", date(2026, 5, 31), "a.htm")
    assert store.documents_at("a.htm") == [SavedDocument("10-Q", None, None)]


def test_the_writers_without_a_reader_are_accepted_and_replaced_without_disturbing_the_readers(store):
    figure = SegmentFigure("us-gaap:Revenues", "Revenues", (("axis", "member", "Member"),), FISCAL_YEAR, 1.0)
    fact = Fact("us-gaap:Assets", "USD", Period(None, date(2026, 5, 31)), 9.0, "acc-1", "10-K", date(2026, 7, 1))
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0)])
    for _ in range(2):
        store.replace_facts("NKE", [fact])
        store.replace_segments("NKE", "acc-1", [figure])
        store.replace_checks("NKE", [CheckResult("balance", 2026, "pass", "")])
        store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
        store.replace_splits("NKE", [Split(date(2015, 12, 24), 2.0)])
    assert [v.line_item for v in store.line_item_values("NKE")] == ["revenue"]


def test_a_committed_transaction_keeps_its_writes(store):
    with store.transaction():
        store.replace_values("NKE", [fy_value("revenue", 2026, 2.0)])
    assert [v.value for v in store.line_item_values("NKE")] == [2.0]


def test_a_failed_transaction_leaves_the_previous_contents(store):
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0)])
    store.upsert_company(company("NKE"), "subject", COLLECTED_AT)
    with pytest.raises(RuntimeError):
        with store.transaction():
            store.replace_values("NKE", [])
            store.upsert_company(company("LULU"), "peer", COLLECTED_AT)
            store.replace_mappings("NKE", "revenue", [LineItemMapping("revenue", "x", None, None, "agent")])
            raise RuntimeError("SEC went away")
    assert [v.value for v in store.line_item_values("NKE")] == [1.0]
    assert [each.company.ticker for each in store.companies()] == ["NKE"]
    assert store.mappings("NKE") == []


def test_nested_transactions_roll_back_together(store):
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0)])
    with pytest.raises(RuntimeError):
        with store.transaction():
            with store.transaction():
                store.replace_values("NKE", [fy_value("revenue", 2026, 2.0)])
            store.add_declaration("NKE", NotReportedDeclaration("capex", None, None))
            raise RuntimeError("late failure")
    assert [v.value for v in store.line_item_values("NKE")] == [1.0]
    assert store.declarations("NKE") == []


def test_a_write_outside_a_transaction_is_kept(store):
    store.add_declaration("NKE", NotReportedDeclaration("capex", None, None))
    assert store.declarations("NKE") == [NotReportedDeclaration("capex", None, None)]


def test_a_whole_collection_reads_back_alike_from_both_stores(context_mini, sqlite_context_mini):
    for context in (context_mini, sqlite_context_mini):
        collect_company(context, subject="MINI", ticker="MINI")
    with closing(context_mini.read_store("MINI")) as memory, closing(sqlite_context_mini.read_store("MINI")) as disk:
        assert memory.companies() == disk.companies()
        assert memory.line_item_values("MINI") == disk.line_item_values("MINI") != []
        assert memory.metrics("MINI") == disk.metrics("MINI") != []
        assert memory.filings("MINI") == disk.filings("MINI") != []
        assert memory.labels("MINI") == disk.labels("MINI") != {}
        assert memory.mappings("MINI") == disk.mappings("MINI")
        for statement in ("income", "balance", "cash_flow"):
            accession = memory.filings("MINI")[0].accession
            assert memory.filed_rows("MINI", accession, statement) == disk.filed_rows("MINI", accession, statement)
            assert memory.calculation_parents("MINI", accession, statement) == disk.calculation_parents(
                "MINI", accession, statement)


@pytest.fixture(params=["sqlite", "in-memory"])
def read_only_store(request, tmp_path):
    storage = SqliteStorage(tmp_path) if request.param == "sqlite" else InMemoryStorage()
    storage.open("NKE").close()
    opened = storage.open_read_only("NKE")
    yield opened
    opened.close()


WRITES = {
    "upsert_company": lambda store: store.upsert_company(company("NKE"), "subject", COLLECTED_AT),
    "replace_filings": lambda store: store.replace_filings("NKE", [filed("0001", date(2026, 7, 1))]),
    "replace_facts": lambda store: store.replace_facts("NKE", []),
    "replace_filed_rows": lambda store: store.replace_filed_rows(
        "NKE", 2026, "0001", [a_filed_row_of("income", 1, date(2025, 6, 1))]),
    "replace_segments": lambda store: store.replace_segments("NKE", "0001", []),
    "replace_calculation_parents": lambda store: store.replace_calculation_parents("NKE", "0001", {}),
    "prune_filed": lambda store: store.prune_filed("NKE", []),
    "replace_values": lambda store: store.replace_values("NKE", [fy_value("revenue", 2026, 1.0)]),
    "replace_metrics": lambda store: store.replace_metrics("NKE", []),
    "replace_checks": lambda store: store.replace_checks("NKE", []),
    "replace_mappings": lambda store: store.replace_mappings("NKE", "revenue", [mapping("early")]),
    "add_declaration": lambda store: store.add_declaration("NKE", NotReportedDeclaration("capex", None, None)),
    "replace_breakdowns": lambda store: store.replace_breakdowns(
        "NKE", "segments", [segments_breakdown(2020, 2026, "Nike")]),
    "replace_breakdown_figures": lambda store: store.replace_breakdown_figures("NKE", []),
    "replace_insider_transactions": lambda store: store.replace_insider_transactions("NKE", []),
    "add_document": lambda store: store.add_document("NKE", "10-K", "0001", None, "doc.htm"),
    "add_text_figure": lambda store: store.add_text_figure(
        "NKE", TextFigure("store_count", "FY2026", 100.0, "count", "doc.htm", "100", "sha-100")),
    "set_price": lambda store: store.set_price("NKE", date(2026, 11, 18), 100.0, "fake"),
    "replace_splits": lambda store: store.replace_splits("NKE", []),
    "replace_projection_case": lambda store: store.replace_projection_case("NKE", a_projection_case()),
}


def test_the_writes_tested_are_every_write_the_store_adds_to_the_read_side():
    assert sorted(WRITES) == sorted(name for name in vars(Store) if not name.startswith("_"))


@pytest.mark.parametrize("write", sorted(WRITES))
def test_every_write_to_a_store_opened_read_only_is_refused(read_only_store, write):
    with pytest.raises(sqlite3.OperationalError, match="^attempt to write a readonly database$"):
        WRITES[write](read_only_store)
    with pytest.raises(sqlite3.OperationalError, match="^attempt to write a readonly database$"):
        with read_only_store.transaction():
            WRITES[write](read_only_store)
    assert read_only_store.companies() == [] and read_only_store.line_item_values("NKE") == []


def a_projected_year(fiscal_year):
    return ProjectionYear(fiscal_year, 50_000.0, 1_500.0, 8.0, 12.0, 6_000.0, 11.0, 5_500.0, 4.0, 1.5)


def a_projection_case(name="base", stage="proposed", *, share_price_year5=120.0, yearly_return_pct=11.5):
    assumptions = ProjectionAssumptions(8.0, 6.0, 11.0, 12.0, 10.0, 11.0, -1.0, 1.5, 5.0, 25.0)
    base_year = ProjectionYear(2026, 46_000.0, 1_520.0, None, 11.0, 5_000.0, 10.0, 4_600.0, 3.3, 1.4)
    return ProjectionCase(
        name, stage, assumptions, ProjectionBase(base_year, 90.0, date(2026, 11, 18)),
        tuple(a_projected_year(2026 + offset) for offset in range(1, 6)), 8.0, share_price_year5,
        yearly_return_pct, datetime(2026, 11, 26, 10, 0))


def test_a_projection_case_is_read_back_as_it_was_stored(store):
    case = a_projection_case()
    store.replace_projection_case("NKE", case)
    assert store.projection_cases("NKE") == [case]


def test_storing_a_case_again_replaces_it_and_leaves_the_others(store):
    for name in ("bull", "base", "bear"):
        store.replace_projection_case("NKE", a_projection_case(name))
    settled = a_projection_case("base", "settled")
    store.replace_projection_case("NKE", settled)
    cases = store.projection_cases("NKE")
    assert [(case.case, case.stage) for case in cases] == [("bull", "proposed"), ("base", "settled"),
                                                           ("bear", "proposed")]
    assert cases[1] == settled


def test_the_cases_are_read_in_the_order_bull_base_bear(store):
    for name in ("bear", "bull", "base"):
        store.replace_projection_case("NKE", a_projection_case(name))
    assert [case.case for case in store.projection_cases("NKE")] == ["bull", "base", "bear"]


def test_the_cases_of_one_ticker_are_not_read_for_another(store):
    store.replace_projection_case("NKE", a_projection_case())
    assert store.projection_cases("LULU") == []


def test_a_case_that_ends_in_a_loss_keeps_its_empty_results(store):
    case = a_projection_case("bear", share_price_year5=None, yearly_return_pct=None)
    store.replace_projection_case("NKE", case)
    [read] = store.projection_cases("NKE")
    assert (read.share_price_year5, read.yearly_return_pct) == (None, None)
    assert read == case


def test_the_stored_splits_are_read_back_oldest_first(store):
    assert store.splits("NKE") == []
    store.replace_splits("NKE", [Split(date(2015, 12, 24), 2.0), Split(date(2012, 4, 2), 3.0)])
    assert store.splits("NKE") == [Split(date(2012, 4, 2), 3.0), Split(date(2015, 12, 24), 2.0)]


def test_the_stored_price_is_read_back(store):
    assert store.price("NKE") is None
    store.set_price("NKE", date(2026, 11, 18), 70.5, "yahoo")
    assert store.price("NKE") == PriceQuote(date(2026, 11, 18), 70.5, "yahoo")

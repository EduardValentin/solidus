from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from solidus.kernel.reuse import BreakdownExample
from solidus.kernel.year_end_changes import YearEndChange
from solidus.kernel.records import (
    Breakdown,
    BreakdownFigure,
    BreakdownMember,
    CheckResult,
    CollectedCompany,
    Company,
    Fact,
    FiledRow,
    GapEvidence,
    Filing,
    InsiderTransaction,
    KnownCompany,
    LineItemMapping,
    LineItemValue,
    MappingExample,
    MetricValue,
    NotReportedDeclaration,
    Period,
    PriceQuote,
    SavedDocument,
    SegmentFigure,
    Split,
    StoredDocument,
    TextFigure,
)
from solidus.collection.ports.errors import UnknownColumn, UnknownTable
from solidus.collection.ports.company_store import READABLE_TABLES, Store

COLLECTED_AT = datetime(2026, 11, 19, 9, 30, tzinfo=UTC)
LATER = datetime(2026, 11, 20, 8, 0, tzinfo=UTC)
FISCAL_YEAR = Period(date(2025, 6, 1), date(2026, 5, 31))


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


def test_upserting_a_company_again_updates_it(store):
    store.upsert_company(company("NKE"), COLLECTED_AT)
    renamed = Company("NKE", "0000320187", "Nike Renamed", "--05-31")
    store.upsert_company(renamed, datetime(2026, 12, 1, 8, 0, tzinfo=UTC))
    assert store.companies() == [CollectedCompany(renamed, datetime(2026, 12, 1, 8, 0, tzinfo=UTC))]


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
    assert store.annual_shares("NKE") == [fy_value("shares_outstanding", 2026, 1.4e9)]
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


def test_a_no_breakdown_declaration_is_kept_once(store, storage):
    for name in ("regions", "channels", "regions"):
        store.add_no_breakdown_declaration("NKE", name)
    assert store.no_breakdown_declarations("NKE") == ["channels", "regions"]
    assert storage.rows("no_breakdown_declarations", "NKE", {}) == [
        {"ticker": "NKE", "name": "channels"}, {"ticker": "NKE", "name": "regions"}]


def test_another_companys_declarations_are_not_listed(store):
    store.add_no_breakdown_declaration("LULU", "regions")
    assert store.no_breakdown_declarations("NKE") == []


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


def test_the_text_figures_of_one_company_come_back_by_name_and_period(store):
    web = TextFigure("guidance", "FY2027", 1.5e9, "USD", "NKE/web/call.md", None, "ab" * 32,
                     "https://investor.example.com/call", "2026-11-19T09:30:00+00:00")
    quoted = TextFigure("buyback", "FY2026", 2e9, "USD", "NKE/q4.md", "a passage of the text", "cd" * 32)
    lulu = TextFigure("guidance", "FY2026", 3e9, "USD", "LULU/q4.md", None, "ef" * 32)
    store.add_text_figure("NKE", web)
    store.add_text_figure("NKE", quoted)
    store.add_text_figure("LULU", lulu)
    assert store.text_figures("NKE") == [quoted, web]
    assert store.text_figures("LULU") == [lulu]
    assert store.text_figures("COST") == []


def test_a_text_figure_of_the_same_name_and_period_replaces_the_earlier_one(store):
    store.add_text_figure("NKE", TextFigure("store_count", "FY2026", 100.0, "count", "doc.htm", "100", "sha-100"))
    newer = TextFigure("store_count", "FY2026", 110.0, "count", "doc.htm", None, "sha-110")
    older_year = TextFigure("store_count", "FY2025", 90.0, "count", "doc.htm", "90", "sha-90")
    store.add_text_figure("NKE", newer)
    store.add_text_figure("NKE", older_year)
    assert store.text_figures("NKE") == [older_year, newer]


def test_documents_at_a_path_come_back_as_the_saved_documents_by_ticker(store):
    store.add_document("NKE", "web", "", None, "NKE/call.md",
                       url="https://investor.example.com/call", saved_at=COLLECTED_AT)
    store.add_document("LULU", "press_release", "acc-1", date(2026, 5, 31), "NKE/call.md")
    store.add_document("NKE", "press_release", "acc-2", date(2026, 5, 31), "NKE/other.md")
    assert store.documents_at("NKE/call.md") == [
        SavedDocument("press_release", None, None),
        SavedDocument("web", "https://investor.example.com/call", COLLECTED_AT)]
    assert store.documents_at("NKE/missing.md") == []


def test_a_companys_documents_are_listed_newest_period_first(store):
    store.add_document("NKE", "web", "", None, "NKE/web/call.md",
                       url="https://investor.example.com/call", saved_at=COLLECTED_AT)
    store.add_document("NKE", "10-K", "acc-1", date(2025, 5, 31), "NKE/old.md")
    store.add_document("NKE", "press_release", "acc-2", date(2026, 5, 31), "NKE/b.md")
    store.add_document("NKE", "10-K", "acc-3", date(2026, 5, 31), "NKE/a.md")
    assert store.documents("NKE") == [
        StoredDocument("10-K", date(2026, 5, 31), "NKE/a.md", accession="acc-3"),
        StoredDocument("press_release", date(2026, 5, 31), "NKE/b.md", accession="acc-2"),
        StoredDocument("10-K", date(2025, 5, 31), "NKE/old.md", accession="acc-1"),
        StoredDocument("web", None, "NKE/web/call.md", "https://investor.example.com/call", COLLECTED_AT)]


def test_another_companys_documents_are_not_listed(store):
    store.add_document("LULU", "10-K", "acc-1", date(2026, 5, 31), "LULU/a.md")
    assert store.documents("NKE") == []


def test_a_document_saved_again_at_the_same_path_replaces_the_earlier_one(store):
    store.add_document("NKE", "10-K", "acc-1", date(2026, 5, 31), "a.htm")
    store.add_document("NKE", "10-Q", "acc-2", date(2026, 5, 31), "a.htm")
    assert store.documents_at("a.htm") == [SavedDocument("10-Q", None, None)]


def test_segment_rows_are_scoped_to_the_company_and_accession(store):
    row = SegmentFigure("mini:Sales", "Sales", (("axis", "member", "Member"),), FISCAL_YEAR, 123.0)
    store.replace_segments("MINI", "report", [row])
    store.replace_segments("MINI", "prior", [replace(row, value=56.0)])
    store.replace_segments("OTHER", "report", [replace(row, value=89.0)])

    assert store.segments("MINI", "report") == [row]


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


def test_year_end_changes_replace_the_companys_earlier_ones(store):
    first = YearEndChange(2017, date(2017, 9, 30), 2018, date(2018, 1, 1), date(2018, 12, 31))
    second = YearEndChange(2021, date(2021, 12, 31), 2023, date(2022, 4, 1), date(2023, 3, 31))
    store.replace_year_end_changes("UAA", [second, first])
    assert store.year_end_changes("UAA") == [first, second]
    assert store.year_end_changes("NKE") == []
    store.replace_year_end_changes("UAA", [second])
    assert store.year_end_changes("UAA") == [second]


def test_a_committed_transaction_keeps_its_writes(store):
    with store.transaction():
        store.replace_values("NKE", [fy_value("revenue", 2026, 2.0)])
    assert [v.value for v in store.line_item_values("NKE")] == [2.0]


def test_a_failed_transaction_leaves_the_previous_contents(store):
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0)])
    store.upsert_company(company("NKE"), COLLECTED_AT)
    with pytest.raises(RuntimeError):
        with store.transaction():
            store.replace_values("NKE", [])
            store.upsert_company(company("LULU"), COLLECTED_AT)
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


def test_the_stored_splits_are_read_back_oldest_first(store):
    assert store.splits("NKE") == []
    store.replace_splits("NKE", [Split(date(2015, 12, 24), 2.0), Split(date(2012, 4, 2), 3.0)])
    assert store.splits("NKE") == [Split(date(2012, 4, 2), 3.0), Split(date(2015, 12, 24), 2.0)]


def test_the_stored_price_is_read_back(store):
    assert store.price("NKE") is None
    store.set_price("NKE", date(2026, 11, 18), 70.5, "yahoo")
    assert store.price("NKE") == PriceQuote(date(2026, 11, 18), 70.5, "yahoo")


WRITERS = sorted(name for name in vars(Store) if not name.startswith("_"))


def test_companies_come_back_with_their_collection_time_by_ticker(store):
    store.upsert_company(company("NKE"), COLLECTED_AT)
    store.upsert_company(company("LULU"), LATER)
    assert store.companies() == [CollectedCompany(company("LULU"), LATER), CollectedCompany(company("NKE"), COLLECTED_AT)]


def test_a_store_opened_read_only_has_no_writing_method(storage):
    reader = storage.open_read_only()
    try:
        assert [name for name in WRITERS if hasattr(reader, name)] == []
        assert reader.companies() == [] and reader.peers("NKE") == []
    finally:
        reader.close()


def test_a_peer_is_linked_once_and_read_by_ticker(store):
    for ticker in ("NKE", "LULU", "DECK"):
        store.upsert_company(company(ticker), COLLECTED_AT)
    for ticker, peer in (("NKE", "LULU"), ("NKE", "DECK"), ("NKE", "LULU"), ("DECK", "LULU")):
        store.link_peer(ticker, peer)
    assert (store.peers("NKE"), store.peers("DECK"), store.peers("LULU")) == (["DECK", "LULU"], ["LULU"], [])
    assert [each.company.ticker for each in store.companies()] == ["DECK", "LULU", "NKE"]


def test_unlinking_removes_one_link_and_unlinking_again_changes_nothing(store):
    for ticker in ("NKE", "LULU", "DECK"):
        store.register_company(company(ticker))
    store.link_peer("NKE", "LULU")
    store.link_peer("NKE", "DECK")
    store.unlink_peer("NKE", "LULU")
    store.unlink_peer("NKE", "LULU")
    assert store.peers("NKE") == ["DECK"]


def test_a_company_is_locked_inside_a_transaction_and_refused_outside_one(store):
    with store.transaction():
        store.lock_company("NKE")
        store.lock_company("NKE")
        store.replace_values("NKE", [fy_value("revenue", 2026, 1.0)])
    with pytest.raises(RuntimeError, match="^lock_company needs an open transaction$"):
        store.lock_company("NKE")
    assert [v.value for v in store.line_item_values("NKE")] == [1.0]


def test_a_moment_without_a_time_zone_is_refused(store):
    with pytest.raises(ValueError, match="time zone"):
        store.upsert_company(company("NKE"), datetime(2026, 11, 19, 9, 30))
    with pytest.raises(ValueError, match="time zone"):
        store.add_document("NKE", "web", "", None, "NKE/web/call.md", saved_at=datetime(2026, 11, 19, 9, 30))
    store.register_company(company("MINI"))
    with pytest.raises(ValueError, match="time zone"):
        store.mark_loaded("MINI", datetime(2026, 11, 19, 9, 30))
    assert store.known_company("MINI").refreshed_at is None
    assert store.companies() == [] and store.documents_at("NKE/web/call.md") == []


def test_text_is_ordered_by_bytes(store):
    same_day = date(2026, 7, 1)
    store.replace_filings("NKE", [filed("acc-a", same_day), filed("acc-B", same_day)])
    assert [f.accession for f in store.filings("NKE")] == ["acc-B", "acc-a"]


def a_row_in_every_table(store):
    for ticker in ("NKE", "LULU"):
        store.upsert_company(company(ticker), COLLECTED_AT)
    store.link_peer("NKE", "LULU")
    store.replace_filings("NKE", [filed("acc-k", date(2026, 7, 1))])
    store.replace_facts("NKE", [Fact("us-gaap:Assets", "USD", Period(None, date(2026, 5, 31)), 9.0, "acc-k", "10-K",
                                     date(2026, 7, 1))])
    store.replace_filed_rows("NKE", 2026, "acc-k", [a_filed_row_of("income", 1, date(2025, 6, 1))])
    store.replace_calculation_parents("NKE", "acc-k", {"balance": {"cash": "current"}})
    store.replace_segments("NKE", "acc-k", [
        SegmentFigure("us-gaap:Revenues", "Revenues", (("axis", "member", "Member"),), FISCAL_YEAR, 1.0)])
    store.replace_values("NKE", a_value_of_every_kind())
    store.replace_metrics("NKE", [
        MetricValue("net_debt", "FY", 2026, None, -3.0, ("long_term_debt", "cash"), ("current_debt",))])
    store.replace_checks("NKE", [CheckResult("balance", 2026, "pass", "")])
    store.replace_year_end_changes("NKE", [YearEndChange(2021, date(2021, 12, 31), 2023, date(2022, 4, 1), date(2023, 3, 31))])
    store.replace_mappings("NKE", "revenue", [mapping("early")])
    store.add_declaration("NKE", NotReportedDeclaration("capex", None, None))
    store.add_no_breakdown_declaration("NKE", "channels")
    store.replace_breakdowns("NKE", "segments", [segments_breakdown(2024, None, "Nike")])
    store.replace_breakdown_figures("NKE", [
        BreakdownFigure("segments", "Nike", 0, 2026, date(2026, 5, 31), 1.0, 100.0, None)])
    store.replace_insider_transactions("NKE", [
        InsiderTransaction("A Jones", "CEO", date(2026, 1, 2), "P", "acquired", 10.0, 5.0, True, "acc-1", "4")])
    store.add_document("NKE", "web", "", None, "NKE/web/call.md", url="https://investor.example.com/call",
                       saved_at=COLLECTED_AT)
    store.add_text_figure("NKE", TextFigure("guidance", "FY2027", 1.5e9, "USD", "NKE/web/call.md", None, "ab" * 32,
                                            "https://investor.example.com/call", "2026-11-19T09:30:00+00:00"))
    store.set_price("NKE", date(2026, 11, 18), 70.5, "yahoo")
    store.set_price_history("NKE", "yahoo", {"close": [70.5]})
    store.replace_splits("NKE", [Split(date(2015, 12, 24), 2.0)])


def test_every_readable_table_returns_exactly_its_pinned_columns(store, storage):
    a_row_in_every_table(store)
    for name, table in READABLE_TABLES.items():
        rows = storage.rows(name, "NKE", {})
        assert rows, name
        assert all(list(row) == list(table.columns) for row in rows), name


def test_rows_hold_plain_values(store, storage):
    a_row_in_every_table(store)
    assert storage.rows("companies", "NKE", {}) == [{
        "ticker": "NKE", "cik": "0000320187", "name": "NKE Inc", "fiscal_year_end": "--05-31",
        "collected_at": "2026-11-19T09:30:00+00:00", "favourite": False, "loaded_at": None, "refreshed_at": None,
        "sic": None}]
    assert storage.rows("peer_links", None, {}) == [{"ticker": "NKE", "peer": "LULU"}]
    [segment] = storage.rows("segments", "NKE", {})
    assert (segment["dimensions"], segment["member_labels"], segment["period_start"]) == (
        [["axis", "member", "Member"]], "Member", "2025-06-01")
    [filed_row] = storage.rows("filed_statement", "NKE", {})
    assert (filed_row["is_total"], filed_row["negated"], filed_row["period_end"]) == (True, False, "2026-05-31")
    [breakdown] = storage.rows("breakdowns", "NKE", {})
    assert breakdown["members"] == [{"name": "Nike", "tags": ["nke:NikeMember"]}]
    [metric] = storage.rows("metrics", "NKE", {})
    assert (metric["inputs"], metric["inputs_not_reported"]) == ("long_term_debt,cash", "current_debt")
    [document] = storage.rows("documents", "NKE", {})
    [figure] = storage.rows("text_figures", "NKE", {})
    assert document["saved_at"] == figure["saved_at"] == "2026-11-19T09:30:00+00:00"


def test_a_filter_is_read_as_its_columns_type_and_none_matches_an_empty_column(store, storage):
    store.replace_values("NKE", a_value_of_every_kind())

    def line_items(table, **filters):
        return [row["line_item"] for row in storage.rows(table, "NKE", filters)]

    assert line_items("income_statement", fiscal_year="2025") == line_items("income_statement", fiscal_year=2025) == ["revenue"]
    assert line_items("income_statement", fiscal_year="not a year") == []
    assert line_items("quarters", value=None) == ["net_income"]
    assert line_items("quarters", period_end="2026-02-28", period_type="Q") == ["revenue", "shares_outstanding"]
    assert line_items("income_statement", line_item="revenue' OR '1'='1") == []
    assert [row["ticker"] for row in storage.rows("income_statement", "LULU", {})] == []


def test_an_unknown_table_and_an_unknown_column_are_named(storage):
    with pytest.raises(UnknownTable, match="^nope is not a table; use one of companies, peer_links, "):
        storage.rows("nope", None, {})
    with pytest.raises(UnknownColumn, match="^income_statement has no column nope$"):
        storage.rows("income_statement", None, {"nope": 1})
    storage.check_table("companies")
    with pytest.raises(UnknownTable):
        storage.check_table("nope")


def test_a_registered_company_is_known_and_not_collected(store, storage):
    store.register_company(company("MINI"))
    assert store.known_company("MINI") == KnownCompany(company("MINI"), False, None, None, None)
    assert store.companies() == []
    [row] = storage.rows("companies", None, {})
    assert (row["ticker"], row["collected_at"]) == ("MINI", None)
    assert store.known_company("NKE") is None


def test_registering_a_known_company_changes_nothing(store):
    store.upsert_company(company("NKE"), COLLECTED_AT)
    store.register_company(Company("NKE", "0000320187", "Nike Renamed", "--05-31"))
    assert store.known_company("NKE") == KnownCompany(company("NKE"), False, COLLECTED_AT, None, None)


def test_collecting_a_registered_company_keeps_its_marks(store):
    store.register_company(company("NKE"))
    store.mark_favourite("NKE")
    store.mark_loaded("NKE", LATER)
    store.upsert_company(company("NKE"), COLLECTED_AT)
    assert store.known_company("NKE") == KnownCompany(company("NKE"), True, COLLECTED_AT, LATER, LATER)


def test_a_company_keeps_its_sic(store):
    registered = Company("REG", "0000000001", "Reg Inc", "--12-31", "6021")
    upserted = Company("UPS", "0000000002", "Ups Inc", "--12-31", "3021")
    store.register_company(registered)
    store.upsert_company(upserted, COLLECTED_AT)
    store.register_company(company("NONE"))
    assert [store.known_company(ticker).company for ticker in ("REG", "UPS", "NONE")] == [
        registered, upserted, company("NONE")]
    assert store.known_company("NONE").company.sic is None


def test_collecting_again_replaces_the_sic(store):
    store.upsert_company(Company("NKE", "0000320187", "NKE Inc", "--05-31", "3021"), COLLECTED_AT)
    store.upsert_company(Company("NKE", "0000320187", "NKE Inc", "--05-31", "3022"), LATER)
    assert store.known_company("NKE").company.sic == "3022"


def test_a_favourite_is_marked_and_unmarked(store):
    store.register_company(company("NKE"))
    store.mark_favourite("NKE")
    assert store.known_company("NKE").favourite is True
    store.unmark_favourite("NKE")
    assert store.known_company("NKE").favourite is False


def test_the_first_load_sets_both_moments_and_a_later_one_moves_only_the_refresh(store):
    store.register_company(company("NKE"))
    store.mark_loaded("NKE", COLLECTED_AT)
    store.mark_loaded("NKE", LATER)
    known = store.known_company("NKE")
    assert (known.loaded_at, known.refreshed_at) == (COLLECTED_AT, LATER)


def test_known_companies_come_back_by_ticker(store):
    store.upsert_company(company("NKE"), COLLECTED_AT)
    store.register_company(company("LULU"))
    assert store.known_companies() == [
        KnownCompany(company("LULU"), False, None, None, None),
        KnownCompany(company("NKE"), False, COLLECTED_AT, None, None)]



def test_price_history_is_replaced_as_one_snapshot(store):
    store.set_price("NKE", date(2026, 11, 18), 70.5, "yahoo")
    store.set_price_history("NKE", "old", {"close": [65]})
    store.set_price_history("NKE", "new", {"close": [65, 70.5]})
    assert store.price_history("NKE") == {"close": [65, 70.5]}
    assert store.rows("price_history", "NKE") == [
        {"ticker": "NKE", "source": "new", "history": {"close": [65, 70.5]}}]


def test_reusable_examples_require_an_active_mapping_and_matching_filed_amount(store):
    row = replace(a_filed_row_of("income", 1, FISCAL_YEAR.start), concept="us-gaap:Overhead",
                  label="General and administrative")
    value = replace(fy_value("general_admin", 2026, row.value), expression=row.concept)
    store.replace_filed_rows("ONE", 2026, "report", [row])
    store.replace_mappings("ONE", "general_admin", [replace(mapping(row.concept, line_item="general_admin"), company_only=False)])
    store.replace_values("ONE", [value])

    assert store.mapping_examples("ONE") == set()
    assert store.mapping_examples("TWO") == {MappingExample("general_admin", row.concept, row.label, "USD", False, True)}
    quarter = replace(row, period=Period(date(2026, 3, 1), FISCAL_YEAR.end))
    store.replace_filed_rows("ONE", 2026, "report", [quarter])
    assert store.mapping_examples("TWO") == set()
    store.replace_filed_rows("ONE", 2026, "report", [row])
    store.replace_values("ONE", [replace(value, value=99)])
    assert store.mapping_examples("TWO") == set()
    store.replace_values("ONE", [value])
    private = mapping(row.concept, line_item="general_admin")
    store.replace_mappings("ONE", "general_admin", [private])
    assert store.mappings("ONE") == [private]
    assert store.mapping_examples("TWO") == set()
    store.replace_mappings("ONE", "general_admin", [])
    assert store.mapping_examples("TWO") == set()


def test_reusable_breakdowns_require_stored_results_for_the_year_range(store):
    breakdown = Breakdown("segments", "revenue", (
        BreakdownMember("Issuer division A", ("us-gaap:AMember",)),
        BreakdownMember("Issuer division B", ("us-gaap:BMember",))), 2025, None, company_only=False)
    store.replace_breakdowns("ONE", "segments", [breakdown])
    assert store.breakdown_examples("TWO") == set()

    store.replace_breakdown_figures("ONE", [BreakdownFigure("segments", "A", 0, 2025, FISCAL_YEAR.end, 9, 60, None)])

    assert store.breakdown_examples("ONE") == set()
    assert store.breakdown_examples("TWO") == {
        BreakdownExample("segments", frozenset({("us-gaap:AMember",), ("us-gaap:BMember",)}))}

    private = replace(breakdown, company_only=True)
    store.replace_breakdowns("ONE", "segments", [private])
    assert store.breakdowns("ONE") == [private]
    assert store.breakdown_examples("TWO") == set()

    mixed = replace(breakdown, members=(breakdown.members[0], BreakdownMember("B", ("other:BMember",))))
    store.replace_breakdowns("ONE", "segments", [mixed])
    assert store.breakdown_examples("TWO") == set()


def test_a_note_example_is_distinct_from_a_statement_example(store):
    row = replace(a_filed_row_of("note", 1, None), concept="us-gaap:AccountsPayableCurrent", label="Accounts payable")
    item = "accounts_payable"
    store.replace_filed_rows("ONE", 2026, "report", [row])
    direct = replace(mapping(row.concept, line_item=item), company_only=False)
    store.replace_mappings("ONE", item, [replace(direct, origin="agent_note")])
    store.replace_values("ONE", [replace(fy_value(item, 2026, row.value), expression=row.concept)])

    example = MappingExample(item, row.concept, row.label, "USD", False, True, from_note=True)
    assert store.mapping_examples("TWO") == {example}

    store.replace_filed_rows("ONE", 2026, "report", [row, replace(row, statement="balance")])
    assert store.mapping_examples("TWO") == {example}
    store.replace_mappings("ONE", item, [direct])
    assert store.mapping_examples("TWO") == {replace(example, from_note=False)}


def test_gap_evidence_belongs_to_one_company_line_and_year(store):
    prior = GapEvidence("interest_expense", 2024, "confirmed_zero", 0, "old", "new", "report",
                        "hash", "No interest was paid.", None)
    recent = replace(prior, fiscal_year=2025, accession="new")
    revised = replace(recent, outcome="reported", value=1000, passage="Interest was $1,000.",
                      number_as_written="1,000", scale="units")

    store.save_gap_evidence("MINI", prior)
    store.save_gap_evidence("MINI", recent)
    store.save_gap_evidence("OTHER", recent)
    store.save_gap_evidence("MINI", revised)

    assert store.gap_evidence("MINI") == [revised, prior]
    assert store.gap_evidence("OTHER") == [recent]


@pytest.mark.parametrize("concept,label", [
    ("issuer:LinesOfCreditCurrent", "Short-term debt"),
    ("us-gaap:LinesOfCreditCurrent", "Short-term debt for Example Corp"),
    ("us-gaap:LinesOfCreditCurrent + issuer:Extra", "Short-term debt"),
])
def test_issuer_specific_examples_stay_local(store, concept, label):
    row = replace(a_filed_row_of("balance", 1, None), concept=concept, label=label)
    direct = replace(mapping(concept, line_item="current_debt"), company_only=False)
    store.replace_filed_rows("ONE", 2026, "report", [row])
    store.replace_mappings("ONE", "current_debt", [direct])
    store.replace_values("ONE", [replace(fy_value("current_debt", 2026, row.value), expression=concept)])

    assert store.mappings("ONE") == [direct]
    assert not store.mapping_examples("TWO")


def test_reopening_a_breakdown_does_not_change_other_companies_or_kinds(store):
    store.add_no_breakdown_declaration("ONE", "regions")
    store.add_no_breakdown_declaration("ONE", "products")
    store.add_no_breakdown_declaration("TWO", "regions")

    store.remove_no_breakdown_declaration("ONE", "regions")

    assert store.no_breakdown_declarations("ONE") == ["products"]
    assert store.no_breakdown_declarations("TWO") == ["regions"]

import logging
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

import pytest

from support.database_states import a_writer_holding_the_lock, kill_a_writer_mid_write
from solidus.kernel.records import (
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
    SavedDocument,
    SegmentFigure,
    Split,
    TextFigure,
)
from solidus.storage.sqlite import sqlite_store
from solidus.storage.sqlite.sqlite_store import SCHEMA_VERSION, SqliteStore
from solidus.collection.ports.errors import (
    DatabaseBusy,
    NotAResearchDatabase,
    SchemaMismatch,
    UnknownColumn,
    UnknownTable,
)

COLLECTED_AT = datetime(2026, 11, 19, 9, 30)


@pytest.fixture
def store(tmp_path):
    return SqliteStore(tmp_path / "NKE.sqlite")


@pytest.fixture
def short_lock_timeout(monkeypatch):
    monkeypatch.setattr("solidus.storage.sqlite.sqlite_store.LOCK_TIMEOUT_SECONDS", 0.01)


def fy_value(line_item, fiscal_year, value, status="resolved"):
    return LineItemValue(line_item, "FY", fiscal_year, None, date(fiscal_year, 5, 31), value, status, None, "")


def company(ticker):
    return Company(ticker, "0000320187", f"{ticker} Inc", "--05-31")


def filed_row(position, negated=False):
    return FiledRow("income", position, 0, "us-gaap:Revenues", "Revenues", False,
                    Period(date(2025, 6, 1), date(2026, 5, 31)), 100.0, negated)


def file_bytes_after_writing(path: Path) -> bytes:
    store = SqliteStore(path)
    store.upsert_company(company("NKE"), "subject", COLLECTED_AT)
    store.upsert_company(company("LULU"), "peer", COLLECTED_AT)
    store.replace_values("NKE", [fy_value("revenue", 2026, 46_398e6), fy_value("net_income", 2026, 5e9)])
    store.replace_mappings("NKE", "operating_income", [
        LineItemMapping("operating_income", "us-gaap:OperatingIncomeLoss", None, None, "default")])
    store.replace_checks("NKE", [CheckResult("balance", 2026, "pass", "")])
    store.close()
    return path.read_bytes()


def test_a_failed_transaction_leaves_previous_contents(store):
    store.replace_values("NKE", [fy_value("revenue", 2026, 46_398e6)])
    with pytest.raises(RuntimeError):
        with store.transaction():
            store.replace_values("NKE", [])
            raise RuntimeError("SEC went away")
    assert store.rows("income_statement", "NKE")[0]["value"] == 46_398e6


def test_agent_mappings_survive_a_replace_of_values(store):
    store.replace_mappings("NKE", "operating_income", [LineItemMapping(
        "operating_income", "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense",
        None, None, "agent")])
    store.replace_values("NKE", [])
    assert [m.origin for m in store.mappings("NKE")] == ["agent"]


def test_a_null_value_is_stored_as_null_not_zero(store):
    store.replace_values("NKE", [fy_value("operating_income", 2026, None, status="unmapped")])
    assert store.rows("income_statement", "NKE", line_item="operating_income")[0]["value"] is None


def test_subject_and_peers_share_one_file(store):
    store.upsert_company(company("NKE"), "subject", COLLECTED_AT)
    store.upsert_company(company("LULU"), "peer", COLLECTED_AT)
    assert {r["ticker"]: r["role"] for r in store.rows("companies")} == {"NKE": "subject", "LULU": "peer"}


def test_unknown_table_is_rejected(store):
    with pytest.raises(UnknownTable, match="^sqlite_master is not a table; use one of companies, .*projection_years$"):
        store.rows("sqlite_master")


def test_identical_write_sequences_on_fresh_files_produce_identical_bytes(tmp_path):
    assert file_bytes_after_writing(tmp_path / "a.sqlite") == file_bytes_after_writing(tmp_path / "b.sqlite")


def test_reopening_an_existing_file_keeps_its_data(tmp_path):
    first = SqliteStore(tmp_path / "NKE.sqlite")
    first.upsert_company(company("NKE"), "subject", COLLECTED_AT)
    first.replace_values("NKE", [fy_value("revenue", 2026, 1.0)])
    first.close()
    second = SqliteStore(tmp_path / "NKE.sqlite")
    assert second.rows("companies")[0]["collected_at"] == COLLECTED_AT.isoformat()
    assert second.rows("income_statement")[0]["value"] == 1.0


def test_statement_views_split_annual_values_by_registry_statement(store):
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0), fy_value("total_assets", 2026, 2.0)])
    assert [r["line_item"] for r in store.rows("income_statement")] == ["revenue"]
    assert [r["line_item"] for r in store.rows("balance_sheet")] == ["total_assets"]
    assert store.rows("cash_flow") == []


def test_quarters_view_holds_quarterly_and_ttm_rows_only(store):
    quarter = LineItemValue("revenue", "Q", 2026, 3, date(2026, 2, 28), 5.0, "resolved", None, "")
    ttm = LineItemValue("revenue", "TTM", 2026, 3, date(2026, 2, 28), 20.0, "resolved", None, "")
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0), quarter, ttm])
    assert [r["period_type"] for r in store.rows("quarters")] == ["Q", "TTM"]


@pytest.mark.parametrize("table, write, read", [
    ("values", lambda s, t: s.replace_values(t, [fy_value("revenue", 2026, 1.0)]), "income_statement"),
    ("metrics", lambda s, t: s.replace_metrics(t, [MetricValue("gross_margin", "FY", 2026, None, 0.4, ("a", "b"))]), "metrics"),
    ("checks", lambda s, t: s.replace_checks(t, [CheckResult("balance", 2026, "pass", "")]), "checks"),
    ("insiders", lambda s, t: s.replace_insider_transactions(
        t, [InsiderTransaction("A B", "CEO", date(2026, 1, 2), "P", "acquired", 10.0, 5.0, True)]),
     "insider_transactions"),
    ("filed", lambda s, t: s.replace_filed_rows(t, 2026, "acc-1", [filed_row(1)]), "filed_statement"),
    ("segments", lambda s, t: s.replace_segments(t, "acc-1", [SegmentFigure(
        "us-gaap:Revenues", "Revenues", (("axis", "member", "Member"),),
        Period(date(2025, 6, 1), date(2026, 5, 31)), 3.0)]), "segments"),
    ("breakdown figures", lambda s, t: s.replace_breakdown_figures(
        t, [BreakdownFigure("segments", "Converse", 1, 2026, date(2026, 5, 31), 1_174e6, 2.5, -3.0)]),
     "breakdown_figures"),
])
def test_replace_only_touches_its_own_ticker(store, table, write, read):
    write(store, "NKE")
    write(store, "LULU")
    write(store, "NKE")
    assert sorted(r["ticker"] for r in store.rows(read)) == ["LULU", "NKE"]


def test_replace_filed_rows_keeps_other_accessions_of_the_same_ticker(store):
    store.replace_filed_rows("NKE", 2025, "acc-old", [filed_row(1)])
    store.replace_filed_rows("NKE", 2026, "acc-new", [filed_row(1), filed_row(2)])
    store.replace_filed_rows("NKE", 2026, "acc-new", [filed_row(1)])
    assert sorted(r["accession"] for r in store.rows("filed_statement", "NKE")) == ["acc-new", "acc-old"]


def test_replace_values_replaces_the_previous_values(store):
    store.replace_values("NKE", [fy_value("revenue", 2025, 1.0), fy_value("revenue", 2026, 2.0)])
    store.replace_values("NKE", [fy_value("revenue", 2026, 3.0)])
    assert [r["value"] for r in store.rows("income_statement", "NKE")] == [3.0]


def test_rows_filters_on_one_and_on_two_columns(store):
    store.replace_values("NKE", [
        fy_value("revenue", 2025, 1.0), fy_value("revenue", 2026, 2.0), fy_value("net_income", 2026, 3.0)])
    assert [r["value"] for r in store.rows("income_statement", line_item="revenue")] == [1.0, 2.0]
    assert [r["value"] for r in store.rows("income_statement", line_item="revenue", fiscal_year=2026)] == [2.0]


def test_rows_are_ordered_by_fiscal_year_then_line_item(store):
    store.replace_values("NKE", [
        fy_value("revenue", 2026, 1.0), fy_value("net_income", 2026, 1.0), fy_value("revenue", 2025, 1.0)])
    assert [(r["fiscal_year"], r["line_item"]) for r in store.rows("income_statement")] == [
        (2025, "revenue"), (2026, "net_income"), (2026, "revenue")]


def test_rows_rejects_an_unknown_filter_column(store):
    with pytest.raises(UnknownColumn):
        store.rows("income_statement", nonsense="x")


def test_a_filter_value_with_a_quote_is_matched_as_data(store):
    store.replace_checks("NKE", [CheckResult("it's", 2026, "pass", "")])
    assert store.rows("checks", name="it's")[0]["name"] == "it's"
    assert store.rows("checks", name="x' OR '1'='1") == []
    assert len(store.rows("checks")) == 1


def mapping_ids(store, ticker):
    return [(row["id"], row["expression"]) for row in store.rows("mappings", ticker)]


def test_a_replace_of_mappings_keeps_the_rows_it_does_not_change_under_their_ids(store):
    early = LineItemMapping("revenue", "early", None, 2019, "agent")
    old = LineItemMapping("revenue", "old", 2020, 2022, "agent")
    store.replace_mappings("NKE", "revenue", [early, old])
    store.replace_mappings("NKE", "net_income", [LineItemMapping("net_income", "b", None, None, "agent")])
    first = mapping_ids(store, "NKE")
    store.replace_mappings("NKE", "revenue", [
        early, LineItemMapping("revenue", "old", 2020, 2020, "agent"),
        LineItemMapping("revenue", "new", 2021, 2022, "agent")])
    assert first == [(1, "early"), (2, "old"), (3, "b")]
    assert mapping_ids(store, "NKE") == [(1, "early"), (3, "b"), (4, "old"), (5, "new")]


def segments_breakdown(start, end, *names):
    members = tuple(BreakdownMember(name, (f"nke:{name}Member",)) for name in names)
    return Breakdown("segments", "revenue", members, start, end)


def test_a_breakdown_round_trips_with_its_members_in_order(store):
    breakdown = Breakdown("segments", "revenue", (
        BreakdownMember("NIKE Brand", ("nke:NikeBrandMember",)),
        BreakdownMember("Converse", ("nke:ConverseMember", "srt:ReportableSegmentsMember"))), 2024, None)
    store.replace_breakdowns("NKE", "segments", [breakdown])
    assert store.breakdowns("NKE") == [breakdown]
    [row] = store.rows("breakdowns", "NKE")
    assert row["members"] == ('[{"name": "NIKE Brand", "tags": ["nke:NikeBrandMember"]}, '
                              '{"name": "Converse", "tags": ["nke:ConverseMember", "srt:ReportableSegmentsMember"]}]')
    assert (row["name"], row["line_item"], row["fiscal_year_from"], row["fiscal_year_to"]) == (
        "segments", "revenue", 2024, None)


def test_breakdown_figures_are_read_by_breakdown_then_year_then_position(store):
    store.replace_breakdown_figures("NKE", [
        BreakdownFigure("segments", "Converse", 1, 2026, date(2026, 5, 31), 1_174e6, 2.5, None),
        BreakdownFigure("segments", "NIKE Brand", 0, 2026, date(2026, 5, 31), 45_222e6, 97.5, 1.2),
        BreakdownFigure("segments", "NIKE Brand", 0, 2025, date(2025, 5, 31), 44_700e6, 97.0, None),
    ])
    assert [(r["fiscal_year"], r["member"], r["period_end"], r["share_pct"], r["growth_pct"])
            for r in store.rows("breakdown_figures", "NKE")] == [
        (2025, "NIKE Brand", "2025-05-31", 97.0, None),
        (2026, "NIKE Brand", "2026-05-31", 97.5, 1.2),
        (2026, "Converse", "2026-05-31", 2.5, None)]


def test_a_segment_figure_with_two_dimensions_round_trips(store):
    figure = SegmentFigure(
        "us-gaap:Revenues", "Revenues",
        (("srt:StatementGeographicalAxis", "country:US", "United States"),
         ("srt:ProductOrServiceAxis", "nke:Footwear", "Footwear")),
        Period(date(2025, 6, 1), date(2026, 5, 31)), 12.5)
    store.replace_segments("NKE", "acc-1", [figure])
    row = store.rows("segments", "NKE")[0]
    assert row["dimensions"] == (
        '[["srt:StatementGeographicalAxis", "country:US", "United States"], '
        '["srt:ProductOrServiceAxis", "nke:Footwear", "Footwear"]]')
    assert row["member_labels"] == "United States | Footwear"
    assert (row["period_start"], row["period_end"], row["value"]) == ("2025-06-01", "2026-05-31", 12.5)


def test_a_negated_filed_row_round_trips(store):
    store.replace_filed_rows("NKE", 2026, "acc-1", [filed_row(1, negated=True), filed_row(2)])
    assert [r["negated"] for r in store.rows("filed_statement", "NKE")] == [True, False]


def test_a_filed_row_keeps_its_unit(store):
    per_share = FiledRow("income", 1, 1, "us-gaap:EarningsPerShareDiluted", "Diluted", False,
                         Period(date(2025, 6, 1), date(2026, 5, 31)), 2.17, False, "USD/shares")
    store.replace_filed_rows("NKE", 2026, "acc-1", [per_share, filed_row(2)])
    assert [r["unit"] for r in store.rows("filed_statement", "NKE")] == ["USD/shares", None]


def test_nested_transactions_roll_back_together(store):
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0)])
    with pytest.raises(RuntimeError):
        with store.transaction():
            with store.transaction():
                store.replace_values("NKE", [fy_value("revenue", 2026, 2.0)])
            store.replace_checks("NKE", [CheckResult("balance", 2026, "pass", "")])
            raise RuntimeError("late failure")
    assert store.rows("income_statement", "NKE")[0]["value"] == 1.0
    assert store.rows("checks") == []


def test_a_write_outside_a_transaction_is_committed_on_its_own(tmp_path):
    first = SqliteStore(tmp_path / "NKE.sqlite")
    first.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
    first.set_price("NKE", date(2026, 11, 19), 71.0, "yahoo")
    other = SqliteStore(tmp_path / "NKE.sqlite")
    assert [r["close"] for r in other.rows("price")] == [71.0]


def _filing(accession, filed):
    return Filing(accession, "10-K", filed, date(2026, 5, 31), "doc.htm", "")


def _facts():
    return [
        Fact("us-gaap:Assets", "USD", Period(None, date(2026, 5, 31)), 9.0, "acc-1", "10-K", date(2026, 7, 1)),
        Fact("us-gaap:Revenues", "USD", Period(date(2025, 6, 1), date(2026, 5, 31)), 4.0,
             "acc-1", "10-K", date(2026, 7, 1)),
    ]


def test_replace_filings_replaces_only_its_ticker_and_sorts_by_filed_then_accession(store):
    later = _filing("acc-b", date(2026, 7, 1))
    earlier = _filing("acc-z", date(2025, 7, 1))
    store.replace_filings("NKE", [later, earlier])
    store.replace_filings("LULU", [_filing("acc-l", date(2026, 3, 1))])
    store.replace_filings("NKE", [later, earlier, _filing("acc-a", date(2026, 7, 1))])
    assert [r["accession"] for r in store.rows("filings", "NKE")] == ["acc-z", "acc-a", "acc-b"]
    assert [r["accession"] for r in store.rows("filings", "LULU")] == ["acc-l"]


def test_replace_facts_replaces_only_its_ticker_and_stores_instant_and_duration_facts(store):
    store.replace_facts("NKE", _facts())
    store.replace_facts("LULU", _facts())
    store.replace_facts("NKE", _facts()[:1])
    assert [r["concept"] for r in store.rows("facts", "NKE")] == ["us-gaap:Assets"]
    lulu = store.rows("facts", "LULU")
    assert [(r["concept"], r["period_start"], r["period_end"]) for r in lulu] == [
        ("us-gaap:Assets", None, "2026-05-31"), ("us-gaap:Revenues", "2025-06-01", "2026-05-31")]


def test_replace_splits_replaces_only_its_ticker_and_sorts_by_date(store):
    store.replace_splits("NKE", [Split(date(2015, 12, 24), 2.0), Split(date(2012, 4, 2), 2.0)])
    store.replace_splits("LULU", [Split(date(2020, 1, 1), 3.0)])
    store.replace_splits("NKE", [Split(date(2024, 1, 1), 4.0), Split(date(2012, 4, 2), 2.0)])
    assert [r["date"] for r in store.rows("splits", "NKE")] == ["2012-04-02", "2024-01-01"]
    assert [r["ratio"] for r in store.rows("splits", "LULU")] == [3.0]


def test_filtering_on_none_matches_null_columns(store):
    quarter = LineItemValue("revenue", "Q", 2026, 3, date(2026, 2, 28), 5.0, "resolved", None, "")
    store.replace_values("NKE", [fy_value("revenue", 2026, 1.0), quarter])
    assert [r["period_type"] for r in store.rows("income_statement", fiscal_quarter=None)] == ["FY"]
    assert [r["period_type"] for r in store.rows("quarters", fiscal_quarter=3)] == ["Q"]


def test_add_document_replaces_the_same_path_and_adds_a_new_path(store):
    store.add_document("NKE", "10-K", "acc-1", date(2026, 5, 31), "a.htm")
    store.add_document("NKE", "10-K", "acc-2", date(2026, 5, 31), "a.htm")
    store.add_document("NKE", "10-Q", "acc-3", None, "b.htm")
    assert [(r["path"], r["accession"]) for r in store.rows("documents", "NKE")] == [
        ("a.htm", "acc-2"), ("b.htm", "acc-3")]


def test_add_text_figure_replaces_the_same_name_and_period(store):
    figure = TextFigure("store_count", "FY2026", 100.0, "count", "doc.htm", "100 stores", "sha-100")
    store.add_text_figure("NKE", figure)
    store.add_text_figure("NKE", TextFigure("store_count", "FY2026", 110.0, "count", "doc.htm", None, "sha-110"))
    store.add_text_figure("NKE", TextFigure("store_count", "FY2025", 90.0, "count", "doc.htm", "90 stores", "sha-90"))
    assert [(r["period"], r["value"]) for r in store.rows("text_figures", "NKE")] == [
        ("FY2025", 90.0), ("FY2026", 110.0)]


def test_upsert_company_twice_updates_the_row(store):
    store.upsert_company(company("NKE"), "peer", COLLECTED_AT)
    renamed = Company("NKE", "0000320187", "Nike Renamed", "--05-31")
    store.upsert_company(renamed, "subject", datetime(2026, 12, 1, 8, 0))
    rows = store.rows("companies")
    assert [(r["name"], r["role"], r["collected_at"]) for r in rows] == [
        ("Nike Renamed", "subject", "2026-12-01T08:00:00")]


def test_replace_segments_keeps_other_accessions(store):
    def figure(value):
        return SegmentFigure("us-gaap:Revenues", "Revenues", (("axis", "member", "Member"),),
                             Period(date(2025, 6, 1), date(2026, 5, 31)), value)
    store.replace_segments("NKE", "acc-old", [figure(1.0)])
    store.replace_segments("NKE", "acc-new", [figure(2.0)])
    store.replace_segments("NKE", "acc-new", [figure(3.0)])
    assert [(r["accession"], r["value"]) for r in store.rows("segments", "NKE")] == [
        ("acc-new", 3.0), ("acc-old", 1.0)]


def test_prune_filed_drops_rows_and_segments_of_other_accessions_of_that_ticker_only(store):
    figure = SegmentFigure("us-gaap:Revenues", "Revenues", (("axis", "member", "Member"),),
                           Period(date(2025, 6, 1), date(2026, 5, 31)), 1.0)
    for ticker in ("NKE", "LULU"):
        for accession in ("acc-old", "acc-new"):
            store.replace_filed_rows(ticker, 2026, accession, [filed_row(1)])
            store.replace_segments(ticker, accession, [figure])
    store.prune_filed("NKE", {"acc-new"})
    assert [r["accession"] for r in store.rows("filed_statement", "NKE")] == ["acc-new"]
    assert [r["accession"] for r in store.rows("segments", "NKE")] == ["acc-new"]
    assert sorted(r["accession"] for r in store.rows("filed_statement", "LULU")) == ["acc-new", "acc-old"]
    assert sorted(r["accession"] for r in store.rows("segments", "LULU")) == ["acc-new", "acc-old"]


def test_calculation_parents_round_trip_per_accession_and_statement_and_are_pruned(store):
    store.replace_calculation_parents("NKE", "acc-old", {"balance": {"cash": "current"}})
    store.replace_calculation_parents("NKE", "acc-new", {"balance": {"cash": "current", "current": "assets"},
                                                         "income": {"cost": "expenses"}})
    assert store.calculation_parents("NKE", "acc-new", "balance") == {"cash": "current", "current": "assets"}
    assert store.calculation_parents("NKE", "acc-new", "income") == {"cost": "expenses"}
    store.prune_filed("NKE", {"acc-new"})
    assert store.calculation_parents("NKE", "acc-old", "balance") == {}
    assert store.calculation_parents("NKE", "acc-new", "balance") == {"cash": "current", "current": "assets"}


def test_insider_transactions_round_trip_their_direction(store):
    sale = InsiderTransaction("A B", "Director", date(2026, 1, 2), "S", "disposed", 10.0, 5.0, True)
    store.replace_insider_transactions("NKE", [sale])
    [row] = store.rows("insider_transactions", "NKE")
    assert (row["code"], row["direction"], row["shares"]) == ("S", "disposed", 10.0)


def test_opening_an_existing_file_for_writing_without_writing_leaves_its_bytes(tmp_path):
    path = tmp_path / "NKE.sqlite"
    before = file_bytes_after_writing(path)
    SqliteStore(path).close()
    assert path.read_bytes() == before


def test_a_read_only_store_reads_and_refuses_to_write(tmp_path):
    path = tmp_path / "NKE.sqlite"
    before = file_bytes_after_writing(path)
    store = SqliteStore.read_only(path)
    assert [row["ticker"] for row in store.rows("companies")] == ["LULU", "NKE"]
    with pytest.raises(sqlite3.OperationalError):
        store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
    store.close()
    assert path.read_bytes() == before


def statements_run(monkeypatch) -> list[str]:
    execute = sqlite_store._Connection.execute
    run = []

    def recording(connection, sql, parameters=()):
        run.append(sql)
        return execute(connection, sql, parameters)

    monkeypatch.setattr(sqlite_store._Connection, "execute", recording)
    return run


def test_a_write_transaction_compacts_the_file_once_it_commits(tmp_path):
    path = tmp_path / "NKE.sqlite"
    store = SqliteStore(path)
    empty = path.stat().st_size
    store.replace_values("NKE", [fy_value("revenue", year, 1.0) for year in range(1900, 2900)])
    store.replace_values("NKE", [])
    store.close()
    assert path.stat().st_size == empty


def test_compaction_runs_after_the_outermost_commit_and_only_once(store, monkeypatch):
    run = statements_run(monkeypatch)
    with store.transaction():
        store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
        with store.transaction():
            store.replace_splits("NKE", [Split(date(2024, 12, 24), 2.0)])
    assert [sql for sql in run if sql in ("BEGIN", "COMMIT", "VACUUM")] == ["BEGIN", "COMMIT", "VACUUM"]


def test_a_transaction_that_wrote_nothing_does_not_compact(store, monkeypatch):
    store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
    run = statements_run(monkeypatch)
    with store.transaction():
        store.rows("price")
    assert "VACUUM" not in run


def test_a_transaction_that_fails_does_not_compact(store, monkeypatch):
    run = statements_run(monkeypatch)
    with pytest.raises(RuntimeError), store.transaction():
        store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
        raise RuntimeError
    assert "VACUUM" not in run


def test_a_read_only_store_never_compacts(tmp_path, monkeypatch):
    path = tmp_path / "NKE.sqlite"
    SqliteStore(path).close()
    store = SqliteStore.read_only(path)
    run = statements_run(monkeypatch)
    with store.transaction():
        store.rows("price")
    with pytest.raises(sqlite3.OperationalError), store.transaction():
        store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
    store.close()
    assert "VACUUM" not in run


def test_opening_a_new_database_does_not_compact(tmp_path, monkeypatch):
    run = statements_run(monkeypatch)
    SqliteStore(tmp_path / "NKE.sqlite").close()
    assert "VACUUM" not in run


def test_compaction_against_a_busy_database_does_not_raise_and_keeps_the_write(store, monkeypatch, caplog):
    execute = sqlite_store._Connection.execute

    def busy_when_compacting(connection, sql, parameters=()):
        if sql == "VACUUM":
            raise DatabaseBusy()
        return execute(connection, sql, parameters)

    monkeypatch.setattr(sqlite_store._Connection, "execute", busy_when_compacting)
    with caplog.at_level(logging.WARNING):
        store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
    assert "another operation is writing" in caplog.text
    assert store.rows("price", "NKE") == [{"ticker": "NKE", "as_of": "2026-11-18", "close": 70.0, "source": "yahoo"}]


def test_compaction_that_fails_does_not_raise_and_keeps_the_write(store, monkeypatch, caplog):
    execute = sqlite_store._Connection.execute

    def full_disk(connection, sql, parameters=()):
        if sql == "VACUUM":
            raise sqlite3.OperationalError("database or disk is full")
        return execute(connection, sql, parameters)

    monkeypatch.setattr(sqlite_store._Connection, "execute", full_disk)
    with caplog.at_level(logging.WARNING):
        store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
    assert "database or disk is full" in caplog.text
    assert store.rows("price", "NKE") == [{"ticker": "NKE", "as_of": "2026-11-18", "close": 70.0, "source": "yahoo"}]


def written_with_version(path: Path, version: int) -> Path:
    SqliteStore(path).close()
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE schema_version SET version = ?", (version,))
    connection.close()
    return path


@pytest.mark.parametrize("open_store", [SqliteStore, SqliteStore.read_only])
def test_a_database_of_another_schema_version_is_refused(tmp_path, open_store):
    path = written_with_version(tmp_path / "NKE.sqlite", SCHEMA_VERSION + 1)
    with pytest.raises(SchemaMismatch, match=(
            f"^this database was written with schema version {SCHEMA_VERSION + 1}; "
            f"this service uses version {SCHEMA_VERSION}; rebuild the image with docker compose build$")):
        open_store(path)


@pytest.mark.parametrize("open_store", [SqliteStore, SqliteStore.read_only])
def test_a_database_written_before_the_report_tables_is_refused_with_its_version(tmp_path, open_store):
    path = written_with_version(tmp_path / "NKE.sqlite", 1)
    with pytest.raises(SchemaMismatch, match=(
            f"^this database was written with schema version 1; this service uses version {SCHEMA_VERSION}$")):
        open_store(path)


@pytest.mark.parametrize("write", [
    lambda s: s.replace_values("NKE", [fy_value("revenue", 2026, 1.0), fy_value("revenue", 2026, 2.0)]),
    lambda s: s.replace_values("NKE", [
        LineItemValue("revenue", "Q", 2026, None, date(2026, 2, 28), 5.0, "resolved", None, ""),
        LineItemValue("revenue", "Q", 2026, None, date(2026, 2, 27), 6.0, "resolved", None, "")]),
    lambda s: s.replace_metrics("NKE", [MetricValue("eps", "FY", 2026, None, 1.0, ()),
                                        MetricValue("eps", "FY", 2026, None, 2.0, ())]),
    lambda s: s.replace_checks("NKE", [CheckResult("x", None, "pass", ""), CheckResult("x", None, "fail", "")]),
    lambda s: s.replace_facts("NKE", [*_facts()[:1], *_facts()[:1]]),
    lambda s: s.replace_breakdown_figures("NKE", [
        BreakdownFigure("segments", "Converse", 1, 2026, date(2026, 5, 31), 1.0, None, None),
        BreakdownFigure("segments", "Converse", 1, 2026, date(2026, 5, 31), 2.0, None, None)]),
])
def test_a_duplicate_period_row_violates_the_unique_index(store, write):
    with pytest.raises(sqlite3.IntegrityError):
        write(store)


def test_insider_rows_carry_the_filing_they_came_from(store):
    original = InsiderTransaction("A B", "Director", date(2026, 1, 2), "S", "disposed", 10.0, 5.0, True,
                                  "acc-1", "4")
    amended = InsiderTransaction("A B", "Director", date(2026, 1, 2), "S", "disposed", 10.0, 5.0, True,
                                 "acc-2", "4/A")
    store.replace_insider_transactions("NKE", [original, amended])
    assert [(row["accession"], row["form"]) for row in store.rows("insider_transactions", "NKE")] == [
        ("acc-1", "4"), ("acc-2", "4/A")]


def test_boolean_columns_read_back_as_booleans(store):
    store.replace_filed_rows("NKE", 2026, "acc-1", [filed_row(1, negated=True)])
    store.replace_insider_transactions("NKE", [
        InsiderTransaction("A B", "CEO", date(2026, 1, 2), "P", "acquired", 10.0, 5.0, True, "acc-1", "4")])
    [filed] = store.rows("filed_statement", "NKE")
    [trade] = store.rows("insider_transactions", "NKE")
    assert filed["is_total"] is False and filed["negated"] is True and trade["open_market"] is True


def test_metric_rows_keep_the_inputs_counted_as_zero(store):
    store.replace_metrics("NKE", [
        MetricValue("net_debt", "FY", 2026, None, 500.0, ("long_term_debt", "current_debt", "cash"),
                    ("current_debt", "short_term_investments")),
        MetricValue("eps", "FY", 2026, None, 1.0, ("net_income", "diluted_shares")),
    ])
    rows = {row["metric"]: row for row in store.rows("metrics", "NKE")}
    assert rows["net_debt"]["inputs_not_reported"] == "current_debt,short_term_investments"
    assert rows["eps"]["inputs_not_reported"] == ""


def test_declarations_round_trip_and_the_same_one_is_stored_once(store):
    every_year = NotReportedDeclaration("research_development", None, None)
    from_2024 = NotReportedDeclaration("research_development", 2024, None)
    store.add_declaration("NKE", every_year)
    store.add_declaration("NKE", from_2024)
    store.add_declaration("NKE", every_year)
    store.add_declaration("NKE", from_2024)
    store.add_declaration("LULU", NotReportedDeclaration("capex", 2020, 2022))
    assert store.declarations("NKE") == [every_year, from_2024]
    assert store.declarations("LULU") == [NotReportedDeclaration("capex", 2020, 2022)]
    assert store.rows("declarations", "NKE") == [
        {"ticker": "NKE", "line_item": "research_development", "fiscal_year_from": None, "fiscal_year_to": None},
        {"ticker": "NKE", "line_item": "research_development", "fiscal_year_from": 2024, "fiscal_year_to": None},
    ]


def test_a_read_only_open_recovers_from_a_writer_killed_mid_write(tmp_path):
    path = tmp_path / "NKE.sqlite"
    before = file_bytes_after_writing(path)
    journal = kill_a_writer_mid_write(path)
    assert journal.exists() and path.read_bytes() != before
    store = SqliteStore.read_only(path)
    assert [row["ticker"] for row in store.rows("companies")] == ["LULU", "NKE"]
    store.close()
    assert not journal.exists() and path.read_bytes() == before


def test_an_empty_file_is_initialised_like_a_new_database(tmp_path):
    path = tmp_path / "NKE.sqlite"
    path.touch()
    store = SqliteStore(path)
    store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
    assert store.rows("price", "NKE") == [{"ticker": "NKE", "as_of": "2026-11-18", "close": 70.0, "source": "yahoo"}]
    store.close()


@pytest.mark.parametrize("open_store", [SqliteStore, SqliteStore.read_only])
def test_a_locked_database_raises_database_busy(tmp_path, short_lock_timeout, open_store):
    path = tmp_path / "NKE.sqlite"
    SqliteStore(path).close()
    with a_writer_holding_the_lock(path), pytest.raises(DatabaseBusy, match=(
            "^another operation is writing to this database; try again shortly$")):
        open_store(path)


def test_a_write_to_a_locked_database_raises_database_busy(short_lock_timeout, store, tmp_path):
    with a_writer_holding_the_lock(tmp_path / "NKE.sqlite"), pytest.raises(DatabaseBusy):
        store.set_price("NKE", date(2026, 11, 18), 70.0, "yahoo")
    assert store.rows("price") == []


def a_text_file(path: Path) -> None:
    path.write_text("version https://git-lfs.github.com/spec/v1\n<<<<<<< HEAD\n")


def a_database_of_another_application(path: Path) -> None:
    sqlite3.connect(path).execute("CREATE TABLE other (x)").connection.close()


def a_truncated_database(path: Path) -> None:
    SqliteStore(path).close()
    path.write_bytes(path.read_bytes()[:5000])


@pytest.mark.parametrize("open_store", [SqliteStore, SqliteStore.read_only])
@pytest.mark.parametrize("make_foreign", [a_text_file, a_database_of_another_application, a_truncated_database])
def test_a_file_that_is_not_a_research_database_is_refused_plainly_and_left_alone(tmp_path, open_store, make_foreign):
    path = tmp_path / "NKE.sqlite"
    make_foreign(path)
    before = path.read_bytes()
    refusal = f"^this file is not a readable research database: {re.escape(str(path))}$"
    with pytest.raises(NotAResearchDatabase, match=refusal):
        open_store(path)
    assert path.read_bytes() == before
    assert sorted(file.name for file in tmp_path.iterdir()) == ["NKE.sqlite"]


def test_a_text_file_beside_a_journal_is_refused_plainly(tmp_path):
    path = tmp_path / "NKE.sqlite"
    a_text_file(path)
    path.with_name("NKE.sqlite-journal").write_text("not a journal")
    with pytest.raises(NotAResearchDatabase):
        sqlite_store.holds_a_database(path)


@pytest.mark.parametrize("open_store", [SqliteStore, SqliteStore.read_only])
@pytest.mark.parametrize("make_unopenable, refusal", [
    (lambda path: written_with_version(path, SCHEMA_VERSION + 1), SchemaMismatch),
    (a_database_of_another_application, NotAResearchDatabase),
    (a_text_file, NotAResearchDatabase),
])
def test_a_failed_open_closes_its_connection(tmp_path, monkeypatch, open_store, make_unopenable, refusal):
    path = tmp_path / "NKE.sqlite"
    make_unopenable(path)
    opened = []
    connect = sqlite_store._connect

    def recording_connect(*arguments, **keywords):
        opened.append(connect(*arguments, **keywords))
        return opened[-1]

    monkeypatch.setattr(sqlite_store, "_connect", recording_connect)
    with pytest.raises(refusal) as raised:
        open_store(path)
    assert type(raised.value) is refusal
    assert opened
    for connection in opened:
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")


def _line_item_value(row):
    return LineItemValue(row["line_item"], row["period_type"], row["fiscal_year"], row["fiscal_quarter"],
                         date.fromisoformat(row["period_end"]), row["value"], row["status"], row["expression"],
                         row["detail"])


def all_four_views(store, ticker, **filters):
    return [row for view in ("income_statement", "balance_sheet", "cash_flow", "quarters")
            for row in store.rows(view, ticker, **filters)]


def a_value_of_every_kind():
    quarter = LineItemValue("revenue", "Q", 2026, 3, date(2026, 2, 28), 5.0, "resolved", "us-gaap:Revenues", "")
    ttm = LineItemValue("net_income", "TTM", 2026, 3, date(2026, 2, 28), None, "unmapped", None, "no source")
    cover_quarter = LineItemValue("shares_outstanding", "Q", 2026, 3, date(2026, 2, 28), 1.5e9, "resolved", None, "")
    return [
        fy_value("total_assets", 2026, 2.0), fy_value("revenue", 2026, 1.0), fy_value("revenue", 2025, 0.5),
        fy_value("cfo", 2026, 3.0), fy_value("shares_outstanding", 2026, 1.4e9), fy_value("net_income", 2026, None, "mismatch"),
        quarter, ttm, cover_quarter,
    ]


def test_the_line_item_values_are_the_rows_of_the_four_views_in_their_order(store):
    store.replace_values("NKE", a_value_of_every_kind())
    store.replace_values("LULU", [fy_value("revenue", 2026, 9.0)])
    assert store.line_item_values("NKE") == [_line_item_value(row) for row in all_four_views(store, "NKE")]
    assert len(store.line_item_values("NKE")) == len(a_value_of_every_kind()) - 1


def test_line_item_values_come_back_as_the_records_that_were_written(store):
    written = a_value_of_every_kind()
    store.replace_values("NKE", written)
    cover_page_year = fy_value("shares_outstanding", 2026, 1.4e9)
    assert sorted(store.line_item_values("NKE"), key=repr) == sorted(
        [value for value in written if value != cover_page_year], key=repr)


def test_line_item_values_can_be_limited_to_one_fiscal_year(store):
    store.replace_values("NKE", a_value_of_every_kind())
    assert [(v.line_item, v.fiscal_year) for v in store.line_item_values("NKE", 2025)] == [("revenue", 2025)]
    assert [r["line_item"] for r in all_four_views(store, "NKE", fiscal_year=2026)] == [
        v.line_item for v in store.line_item_values("NKE", 2026)]


def test_metrics_come_back_as_the_records_that_were_written(store):
    written = [
        MetricValue("net_debt", "FY", 2026, None, -3.0, ("long_term_debt", "cash"), ("current_debt",)),
        MetricValue("gross_margin_pct", "Q", 2026, 3, None, ()),
        MetricValue("gross_margin_pct", "TTM", 2026, 3, 44.5, ("gross_profit", "revenue")),
    ]
    store.replace_metrics("NKE", written)
    store.replace_metrics("LULU", [MetricValue("net_debt", "FY", 2026, None, 1.0, ())])
    assert sorted(store.metrics("NKE"), key=repr) == sorted(written, key=repr)
    assert [(m.metric, m.period_type, m.fiscal_year, m.fiscal_quarter) for m in store.metrics("NKE")] == [
        (r["metric"], r["period_type"], r["fiscal_year"], r["fiscal_quarter"]) for r in store.rows("metrics", "NKE")]


def test_filings_come_back_as_the_records_that_were_written(store):
    written = [
        Filing("acc-q", "10-Q", date(2026, 4, 1), date(2026, 2, 28), "q.htm", "2.02"),
        Filing("acc-k", "10-K", date(2026, 7, 20), date(2026, 5, 31), "k.htm", ""),
        Filing("acc-8k", "8-K", date(2026, 6, 1), None, "e.htm", "5.02,9.01"),
    ]
    store.replace_filings("NKE", written)
    store.replace_filings("LULU", [_filing("acc-l", date(2026, 3, 1))])
    assert store.filings("NKE") == sorted(written, key=lambda f: (f.filed, f.accession))


def a_filed_row_of(statement, position, start, value=1.0):
    return FiledRow(statement, position, 1, f"mini:Concept{position}", f"Label {position}", position == 1,
                    Period(start, date(2026, 5, 31)), value, position == 2, "USD" if position == 1 else None)


def test_filed_rows_come_back_as_the_records_that_were_written(store):
    written = [a_filed_row_of("income", 2, date(2025, 6, 1)), a_filed_row_of("income", 1, date(2025, 6, 1)),
               a_filed_row_of("balance", 1, None)]
    store.replace_filed_rows("NKE", 2026, "acc-k", written)
    store.replace_filed_rows("NKE", 2026, "acc-q", [a_filed_row_of("income", 1, date(2026, 3, 1), 9.0)])
    assert store.filed_rows("NKE", "acc-k", "income") == [written[1], written[0]]
    assert store.filed_rows("NKE", "acc-k", "balance") == [written[2]]
    assert store.filed_rows("NKE", "acc-q", "balance") == []
    assert store.filed_rows("LULU", "acc-k", "income") == []


def test_filed_rows_by_accession_hold_one_statement_of_one_year_and_period(store):
    first_year = a_filed_row_of("income", 1, date(2025, 6, 1))
    second_position = a_filed_row_of("income", 2, date(2025, 6, 1))
    nine_months = a_filed_row_of("income", 1, date(2025, 9, 1), 4.0)
    other_period = FiledRow("income", 1, 1, "mini:Concept1", "Label 1", False,
                            Period(date(2024, 6, 1), date(2025, 5, 31)), 7.0)
    store.replace_filed_rows("NKE", 2026, "acc-b", [second_position, first_year, other_period])
    store.replace_filed_rows("NKE", 2026, "acc-a", [nine_months])
    store.replace_filed_rows("NKE", 2025, "acc-old", [first_year])
    store.replace_filed_rows("NKE", 2026, "acc-bs", [a_filed_row_of("balance", 1, None)])
    assert store.filed_rows_by_accession("NKE", "income", 2026, date(2026, 5, 31)) == {
        "acc-a": [nine_months], "acc-b": [first_year, second_position]}
    assert list(store.filed_rows_by_accession("NKE", "income", 2026, date(2026, 5, 31))) == ["acc-a", "acc-b"]
    assert store.filed_rows_by_accession("NKE", "income", 2027, date(2026, 5, 31)) == {}
    assert store.filed_rows_by_accession("LULU", "income", 2026, date(2026, 5, 31)) == {}


def test_labels_are_the_latest_fiscal_year_label_of_each_concept(store):
    old = FiledRow("income", 1, 0, "us-gaap:Revenues", "Sales", False, Period(date(2024, 6, 1), date(2025, 5, 31)), 1.0)
    new = FiledRow("income", 1, 0, "us-gaap:Revenues", "Revenues", False, Period(date(2025, 6, 1), date(2026, 5, 31)), 2.0)
    other = FiledRow("balance", 2, 0, "us-gaap:Assets", "Total assets", True, Period(None, date(2026, 5, 31)), 3.0)
    store.replace_filed_rows("NKE", 2026, "acc-a", [new, other])
    store.replace_filed_rows("NKE", 2025, "acc-z", [old])
    store.replace_filed_rows("LULU", 2026, "acc-l", [FiledRow(
        "income", 1, 0, "us-gaap:Revenues", "Net revenue", False, Period(None, date(2026, 5, 31)), 1.0)])
    assert store.labels("NKE") == {"us-gaap:Revenues": "Revenues", "us-gaap:Assets": "Total assets"}
    assert store.labels("MISSING") == {}


def test_breakdown_figures_come_back_as_the_records_that_were_written(store):
    written = [
        BreakdownFigure("segments", "Converse", 1, 2026, date(2026, 5, 31), 1_174e6, 2.5, None),
        BreakdownFigure("segments", "NIKE Brand", 0, 2026, date(2026, 5, 31), 45_222e6, 97.5, 1.2),
        BreakdownFigure("segments", "NIKE Brand", 0, 2025, date(2025, 5, 31), None, None, None),
    ]
    store.replace_breakdown_figures("NKE", written)
    store.replace_breakdown_figures("LULU", [written[0]])
    assert store.breakdown_figures("NKE") == [written[2], written[1], written[0]]


def test_insider_transactions_come_back_as_the_records_that_were_written(store):
    written = [
        InsiderTransaction("B Smith", "CFO", date(2026, 2, 3), "S", "disposed", 200.0, None, False, "acc-2", "4"),
        InsiderTransaction("A Jones", "CEO", date(2026, 1, 2), "P", "acquired", 10.0, 5.0, True, "acc-1", "4"),
    ]
    store.replace_insider_transactions("NKE", written)
    store.replace_insider_transactions("LULU", [written[0]])
    assert store.insider_transactions("NKE") == [written[1], written[0]]


def test_text_figures_come_back_as_the_records_that_were_written(store):
    web = TextFigure("guidance", "FY2027", 1.5e9, "USD", "tickers/NKE/.raw/web/call.md", None, "ab" * 32,
                     "https://investor.example.com/call", "2026-11-19T09:30:00")
    quoted = TextFigure("buyback", "FY2026", 2e9, "USD", "tickers/NKE/.raw/q4.md", "a passage of the text", "cd" * 32)
    store.add_text_figure("NKE", web)
    store.add_text_figure("LULU", quoted)
    assert store.text_figures() == [quoted, web]


def test_documents_at_a_path_come_back_as_the_saved_documents(store):
    store.add_document("NKE", "web", "", None, "tickers/NKE/.raw/call.md",
                       url="https://investor.example.com/call", saved_at=COLLECTED_AT)
    store.add_document("LULU", "press_release", "acc-1", date(2026, 5, 31), "tickers/NKE/.raw/call.md")
    store.add_document("NKE", "press_release", "acc-2", date(2026, 5, 31), "tickers/NKE/.raw/other.md")
    assert store.documents_at("tickers/NKE/.raw/call.md") == [
        SavedDocument("press_release", None, None),
        SavedDocument("web", "https://investor.example.com/call", COLLECTED_AT)]
    assert store.documents_at("tickers/NKE/.raw/missing.md") == []


def test_companies_come_back_with_their_collection_time(store):
    store.upsert_company(company("NKE"), "subject", COLLECTED_AT)
    store.upsert_company(company("LULU"), "peer", datetime(2026, 11, 20, 8, 0))
    assert store.companies() == [
        CollectedCompany(company("LULU"), datetime(2026, 11, 20, 8, 0)),
        CollectedCompany(company("NKE"), COLLECTED_AT)]


def make_it_a_version_2_database(path: Path) -> None:
    with closing(sqlite3.connect(path, isolation_level=None)) as connection:
        connection.execute("DROP TABLE projection_case")
        connection.execute("DROP TABLE projection_year")
        connection.execute("UPDATE schema_version SET version = 2")


def stored_version(path: Path) -> int:
    with closing(sqlite3.connect(path)) as connection:
        [(version,)] = connection.execute("SELECT version FROM schema_version").fetchall()
    return version


def rows_before_projections(store) -> list:
    return [store.rows(table) for table in ("companies", "income_statement", "mappings", "checks")]


@pytest.mark.parametrize("open_store", [SqliteStore, SqliteStore.read_only], ids=["writable", "read-only"])
def test_a_version_2_database_gains_the_projection_tables_when_opened(tmp_path, open_store):
    path = tmp_path / "NKE.sqlite"
    file_bytes_after_writing(path)
    intact = SqliteStore(path)
    expected = rows_before_projections(intact)
    intact.close()
    make_it_a_version_2_database(path)
    store = open_store(path)
    assert store.projection_cases("NKE") == []
    assert rows_before_projections(store) == expected
    assert [store.rows("projections"), store.rows("projection_years")] == [[], []]
    store.close()
    assert stored_version(path) == SCHEMA_VERSION == 3


def schema_rows(path: Path) -> list:
    with closing(sqlite3.connect(path)) as connection:
        return sorted(connection.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall(),
            key=repr)


def test_a_migrated_version_2_database_has_the_schema_of_a_new_one(tmp_path):
    fresh, migrated = tmp_path / "fresh.sqlite", tmp_path / "migrated.sqlite"
    SqliteStore(fresh).close()
    SqliteStore(migrated).close()
    make_it_a_version_2_database(migrated)
    SqliteStore(migrated).close()
    assert schema_rows(migrated) == schema_rows(fresh)


def test_a_read_only_open_at_the_current_version_succeeds_while_a_writer_holds_the_reserved_lock(tmp_path):
    path = tmp_path / "NKE.sqlite"
    file_bytes_after_writing(path)
    with closing(sqlite3.connect(path, isolation_level=None)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        store = SqliteStore.read_only(path)
        assert [row["ticker"] for row in store.rows("companies")] == ["LULU", "NKE"]
        store.close()
        writer.execute("ROLLBACK")


@pytest.mark.parametrize("open_store", [SqliteStore, SqliteStore.read_only], ids=["writable", "read-only"])
def test_a_migrated_database_has_the_two_singular_projection_tables_and_their_indexes(tmp_path, open_store):
    path = tmp_path / "NKE.sqlite"
    file_bytes_after_writing(path)
    make_it_a_version_2_database(path)
    open_store(path).close()
    with closing(sqlite3.connect(path)) as connection:
        names = {name for (name,) in connection.execute(
            "SELECT name FROM sqlite_master WHERE name LIKE 'projection%'")}
    assert names == {"projection_case", "projection_year", "projection_case_key", "projection_year_key"}

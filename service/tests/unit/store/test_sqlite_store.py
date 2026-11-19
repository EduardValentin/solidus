from datetime import date, datetime
from pathlib import Path

import pytest

from research_data.aggregate.metrics import MetricValue
from research_data.aggregate.segments import SegmentFigure
from research_data.domain.records import (
    CheckResult,
    Company,
    FiledRow,
    InsiderTransaction,
    LineItemMapping,
    LineItemValue,
    Period,
)
from research_data.store.sqlite_store import SqliteStore, UnknownColumn, UnknownTable

COLLECTED_AT = datetime(2026, 11, 19, 9, 30)


@pytest.fixture
def store(tmp_path):
    return SqliteStore(tmp_path / "NKE.sqlite")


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
    store.add_mapping("NKE", LineItemMapping("operating_income", "us-gaap:OperatingIncomeLoss", None, None, "default"))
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
    store.add_mapping("NKE", LineItemMapping(
        "operating_income", "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense",
        None, None, "agent"))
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
    with pytest.raises(UnknownTable):
        store.rows("sqlite_master")


def test_identical_writes_produce_identical_bytes(tmp_path):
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
        t, [InsiderTransaction("A B", "CEO", date(2026, 1, 2), "P", 10.0, 5.0, True)]), "insider_transactions"),
    ("filed", lambda s, t: s.replace_filed_rows(t, 2026, "acc-1", [filed_row(1)]), "filed_statement"),
    ("segments", lambda s, t: s.replace_segments(t, "acc-1", [SegmentFigure(
        "us-gaap:Revenues", "Revenues", (("axis", "member", "Member"),),
        Period(date(2025, 6, 1), date(2026, 5, 31)), 3.0)]), "segments"),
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


def test_a_new_mapping_replaces_an_overlapping_one_and_keeps_a_disjoint_one(store):
    store.add_mapping("NKE", LineItemMapping("revenue", "old-early", None, 2019, "agent"))
    store.add_mapping("NKE", LineItemMapping("revenue", "old-late", 2020, None, "agent"))
    store.add_mapping("NKE", LineItemMapping("revenue", "new", 2022, 2024, "agent"))
    assert [(m.expression, m.fiscal_year_from, m.fiscal_year_to) for m in store.mappings("NKE")] == [
        ("old-early", None, 2019), ("new", 2022, 2024)]


def test_mappings_of_other_line_items_and_tickers_are_untouched(store):
    store.add_mapping("NKE", LineItemMapping("revenue", "a", None, None, "agent"))
    store.add_mapping("NKE", LineItemMapping("net_income", "b", None, None, "agent"))
    store.add_mapping("LULU", LineItemMapping("revenue", "c", None, None, "agent"))
    store.add_mapping("NKE", LineItemMapping("revenue", "d", None, None, "agent"))
    assert [m.expression for m in store.mappings("NKE")] == ["b", "d"]
    assert [m.expression for m in store.mappings("LULU")] == ["c"]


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
    assert [r["negated"] for r in store.rows("filed_statement", "NKE")] == [1, 0]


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

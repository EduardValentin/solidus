from contextlib import closing
from dataclasses import replace

import pytest

from disk_context import disk_context
from research_data.usecases.collect_company import collect_company

FULL_WINDOW_YEARS = 10

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def full_window_context(live_context, tmp_path_factory):
    return disk_context(tmp_path_factory.mktemp("fiscal-year-names"), replace(live_context, years=FULL_WINDOW_YEARS))


@pytest.mark.parametrize("ticker, year_end, name", [
    ("KR", "2026-01-31", 2025), ("WMT", "2026-01-31", 2026), ("LULU", "2026-02-01", 2025), ("NKE", "2026-05-31", 2026),
])
def test_a_fiscal_year_carries_the_companys_own_name(full_window_context, ticker, year_end, name):
    receipt = collect_company(full_window_context, subject=ticker, ticker=ticker)
    assert receipt.status != "failed", receipt.reason
    with closing(full_window_context.read_store(ticker)) as store:
        revenue = sorted(
            (row for row in store.rows("income_statement", ticker)
             if row["line_item"] == "revenue" and row["period_type"] == "FY"),
            key=lambda row: row["fiscal_year"],
        )
    assert {row["period_end"]: row["fiscal_year"] for row in revenue}[year_end] == name
    years = [row["fiscal_year"] for row in revenue]
    ends = [row["period_end"] for row in revenue]
    assert years == list(range(years[0], years[0] + len(years)))
    assert all(earlier < later for earlier, later in zip(ends, ends[1:]))

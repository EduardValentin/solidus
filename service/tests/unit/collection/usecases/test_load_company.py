from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from contextlib import closing

import pytest

from fakes.journal import journaled
from solidus.collection.ports.company_store import READABLE_TABLES
from solidus.collection.ports.facade import PriceUnavailable
from solidus.collection.usecases.breakdowns import propose_breakdown
from solidus.collection.usecases.load_company import DOCUMENTS, PRICE, STATEMENTS, load_company
from solidus.companies.usecases.gaps import company_gaps
from solidus.kernel.facade import Job, JobFailed
from support.fixtures import COLLECTED_AT

BUSY = "another operation is writing to this database; try again shortly"
LATER = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
STEPS = [STATEMENTS, DOCUMENTS, PRICE]

JOB = Job(1, "load_company", "MINI", {}, "running", None, None, COLLECTED_AT, COLLECTED_AT, None)


class UnavailablePrices:
    def latest_close(self, ticker):
        raise PriceUnavailable(ticker, "no quote")

    def splits(self, ticker):
        return []


def run(context) -> list[str]:
    notes: list[str] = []
    load_company(context, JOB, notes.append)
    return notes


def known(context):
    with closing(context.read_store()) as store:
        return store.known_company("MINI")


def rows_of(context, table):
    with closing(context.read_store()) as store:
        return store.rows(table, "MINI")


def price_of(context):
    with closing(context.read_store()) as store:
        return store.price("MINI")


def without_price(context):
    return replace(context, prices=UnavailablePrices())


def test_each_step_is_noted_as_progress(context_mini):
    assert run(context_mini) == STEPS
    company = known(context_mini)
    assert company.collected_at == company.loaded_at == company.refreshed_at == COLLECTED_AT
    assert rows_of(context_mini, "income_statement")
    assert rows_of(context_mini, "documents")
    assert price_of(context_mini) is not None


def with_failing_sec(context):
    context.sec.fail_on = {"company_facts.json"}
    return context


def tables_with_rows(context):
    return {table for table in READABLE_TABLES if rows_of(context, table)}


def load_moments(context) -> tuple[datetime | None, datetime | None]:
    company = known(context)
    return (company.loaded_at, company.refreshed_at) if company else (None, None)


@dataclass(frozen=True)
class SourceFailure:
    failing: Callable
    reason: str
    notes_before_failure: list[str]
    empty_tables: tuple[str, ...]
    filled_tables: tuple[str, ...]


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(
            SourceFailure(
                failing=with_failing_sec,
                reason="SEC returned 503 for company_facts.json",
                notes_before_failure=STEPS[:1],
                empty_tables=tuple(READABLE_TABLES),
                filled_tables=(),
            ),
            id="sec_fails_in_the_first_step",
        ),
        pytest.param(
            SourceFailure(
                failing=without_price,
                reason="price data for MINI is unavailable: no quote",
                notes_before_failure=STEPS,
                empty_tables=(),
                filled_tables=("income_statement", "documents"),
            ),
            id="price_fails_in_the_third_step",
        ),
    ],
)
def test_a_source_failure_fails_the_job_leaves_no_partial_rows_and_a_retry_completes_it(context_mini, failure):
    notes: list[str] = []
    with pytest.raises(JobFailed, match=f"^{failure.reason}$"):
        load_company(failure.failing(context_mini), JOB, notes.append)
    assert notes == failure.notes_before_failure
    assert tables_with_rows(context_mini).isdisjoint(failure.empty_tables)
    assert tables_with_rows(context_mini) >= set(failure.filled_tables)
    assert price_of(context_mini) is None
    assert load_moments(context_mini) == (None, None)
    context_mini.sec.fail_on = set()
    run(context_mini)
    assert load_moments(context_mini) == (COLLECTED_AT, COLLECTED_AT)
    assert rows_of(context_mini, "income_statement")
    assert rows_of(context_mini, "documents")
    assert price_of(context_mini) is not None


def missing_breakdowns(context):
    with closing(context.read_store()) as store:
        return company_gaps(store, "MINI", store.line_item_values("MINI"))["breakdowns"]


def test_a_load_leaves_no_gap_for_a_breakdown_the_rule_settled(context_mini):
    run(context_mini)
    assert missing_breakdowns(context_mini) == ["regions", "products", "channels"]


def test_a_refresh_keeps_the_breakdown_an_agent_saved(context_mini):
    run(context_mini)
    members = [{"name": "Northern", "tags": ["mini:NorthMember"]}, {"name": "Southern", "tags": ["mini:SouthMember"]}]
    assert propose_breakdown(
        context_mini, ticker="MINI", name="segments", members=members, fiscal_year_from=2025).accepted
    proposed = rows_of(context_mini, "breakdowns")
    run(replace(context_mini, now=lambda: LATER))
    assert rows_of(context_mini, "breakdowns") == proposed
    assert [row["member"] for row in rows_of(context_mini, "breakdown_figures")] == ["Northern", "Southern"]


def test_a_refresh_moves_the_refresh_and_keeps_the_first_load(context_mini):
    run(context_mini)
    run(replace(context_mini, now=lambda: LATER))
    company = known(context_mini)
    assert (company.loaded_at, company.refreshed_at) == (COLLECTED_AT, LATER)


def test_a_failed_refresh_changes_neither_moment(context_mini):
    run(context_mini)
    with pytest.raises(JobFailed):
        load_company(replace(without_price(context_mini), now=lambda: LATER), JOB, lambda _: None)
    company = known(context_mini)
    assert (company.loaded_at, company.refreshed_at) == (COLLECTED_AT, COLLECTED_AT)


def test_a_collection_with_gaps_is_not_a_failure(context_without_proxy):
    assert run(context_without_proxy) == STEPS


def test_a_company_locked_too_long_fails_the_job_with_the_stores_reason(context_mini):
    context_mini.storage.busy = True
    with pytest.raises(JobFailed, match=f"^{BUSY}$"):
        run(context_mini)


def test_the_company_is_locked_before_it_is_marked_loaded(context_mini):
    context, journal = journaled(context_mini)
    run(context)
    names = [name for name, _ in journal]
    marked = names.index("mark_loaded")
    assert journal[marked - 1] == ("lock_company", ("MINI",))
    assert names[marked - 2] == "transaction"

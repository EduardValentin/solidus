from dataclasses import replace
from datetime import UTC, datetime
from contextlib import closing

import pytest

from fakes.journal import journaled
from solidus.collection.ports.company_store import READABLE_TABLES
from solidus.collection.ports.facade import PriceUnavailable
from solidus.collection.usecases.load_company import DOCUMENTS, PRICE, STATEMENTS, load_company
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


def failing_sec(context):
    context.sec.fail_on = {"company_facts.json"}
    return context


def tables_with_rows(context):
    return {table for table in READABLE_TABLES if rows_of(context, table)}


@pytest.mark.parametrize(
    ("failing", "reason", "notes_before_failure", "empty_tables", "filled_tables"),
    [
        pytest.param(
            failing_sec,
            "SEC returned 503 for company_facts.json",
            STEPS[:1],
            READABLE_TABLES,
            (),
            id="sec_fails_in_the_first_step",
        ),
        pytest.param(
            without_price,
            "price data for MINI is unavailable: no quote",
            STEPS,
            (),
            ("income_statement", "documents"),
            id="price_fails_in_the_third_step",
        ),
    ],
)
def test_a_source_failure_fails_the_job_leaves_no_partial_rows_and_a_retry_completes_it(
    context_mini, failing, reason, notes_before_failure, empty_tables, filled_tables
):
    notes: list[str] = []
    with pytest.raises(JobFailed, match=f"^{reason}$"):
        load_company(failing(context_mini), JOB, notes.append)
    assert notes == notes_before_failure
    assert tables_with_rows(context_mini).isdisjoint(empty_tables)
    assert tables_with_rows(context_mini) >= set(filled_tables)
    assert price_of(context_mini) is None
    company = known(context_mini)
    assert company is None or (company.loaded_at, company.refreshed_at) == (None, None)
    context_mini.sec.fail_on = set()
    run(context_mini)
    assert known(context_mini).loaded_at == COLLECTED_AT
    assert rows_of(context_mini, "income_statement")
    assert rows_of(context_mini, "documents")
    assert price_of(context_mini) is not None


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

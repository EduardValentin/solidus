import pytest

from solidus.runs.ports.facade import ModelUsage, UnknownRun, UsageRow

ALFA = "ALFA"
BRAV = "BRAV"
COMPANIES = (ALFA, BRAV)
USAGE = (ModelUsage("small-model", 10, 20, 30, 40), ModelUsage("large-model", 1, 2, 3, 4))


def create(store, company=ALFA, kind="single_agent"):
    return store.create(kind, company, {"agent": "data-collector", "input": "Read."}, 2.0)


def test_a_new_run_is_queued_with_nothing_used(run_store):
    run = create(run_store)

    assert (run.kind, run.company, run.status, run.budget_usd) == ("single_agent", ALFA, "queued", 2.0)
    assert dict(run.request) == {"agent": "data-collector", "input": "Read."}
    assert (run.usage, run.estimated_usd, run.cancel_requested) == ((), 0.0, False)
    assert (run.error, run.result, run.conversation, run.job_id, run.started_at, run.finished_at) == (None,) * 6
    assert run.created_at is not None
    assert run_store.get(run.id) == run
    assert run_store.get(run.id + 1000) is None


def test_a_run_keeps_its_job(run_store, queue_job):
    run = create(run_store)
    job_id = queue_job(ALFA)

    run_store.attach_job(run.id, job_id)

    assert run_store.get(run.id).job_id == job_id


def test_only_a_queued_run_starts(run_store):
    run, ended = create(run_store), create(run_store)
    run_store.finish(ended.id, "cancelled", None, None, None)

    run_store.start(run.id)
    started = run_store.get(run.id)
    run_store.start(run.id)
    run_store.start(ended.id)

    assert started.status == "running" and started.started_at is not None
    assert run_store.get(run.id) == started
    assert (run_store.get(ended.id).status, run_store.get(ended.id).started_at) == ("cancelled", None)


def test_a_finished_run_is_not_changed_again(run_store):
    run = create(run_store)
    run_store.start(run.id)
    run_store.finish(run.id, "completed", None, "Revenue is stored.", "session-1")
    finished = run_store.get(run.id)

    run_store.finish(run.id, "failed", "too late", None, None)
    run_store.request_cancel(run.id)

    assert (finished.status, finished.result, finished.conversation) == ("completed", "Revenue is stored.", "session-1")
    assert finished.finished_at is not None
    assert run_store.get(run.id) == finished


def test_a_cancel_request_is_remembered(run_store):
    run = create(run_store)

    run_store.request_cancel(run.id)
    run_store.request_cancel(run.id)

    assert (run_store.get(run.id).cancel_requested, run_store.get(run.id).status) == (True, "queued")


def test_usage_replaces_what_was_stored(run_store):
    run = create(run_store)

    run_store.set_usage(run.id, USAGE[:1], 0.1)
    run_store.set_usage(run.id, USAGE, 0.25)

    assert (run_store.get(run.id).usage, run_store.get(run.id).estimated_usd) == (USAGE, 0.25)


def test_events_are_numbered_from_one_and_read_after_a_number(run_store):
    run, other = create(run_store), create(run_store)
    added = [run_store.add_event(run.id, step, "text", {"text": text})
             for step, text in ((None, "one"), ("agent", "two"), ("agent", "three"))]
    elsewhere = run_store.add_event(other.id, None, "text", {"text": "other"})

    assert [event.seq for event in added] == [1, 2, 3]
    assert elsewhere.seq == 1
    assert (added[1].run_id, added[1].step, added[1].kind, dict(added[1].payload)) == (
        run.id, "agent", "text", {"text": "two"})
    assert run_store.events(run.id, 0, 10) == (added, 0)
    assert run_store.events(run.id, 1, 1) == (added[1:2], 1)
    assert run_store.events(run.id, 3, 10) == ([], 0)


def test_an_event_for_an_unknown_run_is_refused(run_store):
    with pytest.raises(UnknownRun, match="no run 4242"):
        run_store.add_event(4242, None, "text", {})


def test_active_runs_are_listed_for_a_company(run_store):
    queued, running, ended = create(run_store), create(run_store), create(run_store)
    elsewhere = create(run_store, BRAV, "other_kind")
    run_store.start(running.id)
    run_store.finish(ended.id, "failed", "broke", None, None)

    def listed(company=None, kind=None, active=False, limit=10, offset=0):
        runs, more = run_store.list(company, kind, active, limit, offset)
        return [run.id for run in runs], more

    assert listed(ALFA, active=True) == ([running.id, queued.id], 0)
    assert listed(ALFA) == ([ended.id, running.id, queued.id], 0)
    assert listed() == ([elsewhere.id, ended.id, running.id, queued.id], 0)
    assert listed(kind="other_kind") == ([elsewhere.id], 0)
    assert listed(limit=2) == ([elsewhere.id, ended.id], 2)
    assert listed(limit=2, offset=1) == ([ended.id, running.id], 1)


def test_usage_rows_are_every_run_newest_first(run_store):
    old, new = create(run_store), create(run_store, BRAV, "other_kind")
    run_store.start(old.id)
    run_store.set_usage(old.id, USAGE, 0.25)
    run_store.finish(old.id, "failed", "broke", "a long result", None)

    rows = run_store.usage_rows(None)

    ended = run_store.get(old.id)
    assert [row.run_id for row in rows] == [new.id, old.id]
    assert rows[1] == UsageRow(old.id, "single_agent", "data-collector", ALFA, "failed", USAGE, 0.25,
                               ended.created_at, ended.started_at, ended.finished_at)
    assert (rows[0].kind, rows[0].usage, rows[0].estimated_usd, rows[0].started_at) == ("other_kind", (), 0.0, None)


def test_usage_rows_of_one_company_hold_only_its_runs(run_store):
    first, _, third = create(run_store), create(run_store, BRAV), create(run_store)

    assert [row.run_id for row in run_store.usage_rows(ALFA)] == [third.id, first.id]
    assert run_store.usage_rows("NOPE") == []


def test_a_one_agent_run_carries_its_agent(run_store):
    create(run_store)
    run_store.create("other_kind", ALFA, {}, 2.0)

    assert [row.agent for row in run_store.usage_rows(None)] == [None, "data-collector"]

from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import COLLECTION_KINDS, JobFailed

from fakes import InMemoryJobQueue


def _collection_runner(queue, handler):
    return JobRunner(queue, COLLECTION_KINDS, {kind: handler for kind in COLLECTION_KINDS})


def _does_nothing(job, note):
    pass


def _raising(error):
    def handler(job, note):
        raise error

    return handler


def test_a_job_left_running_is_failed_on_recovery():
    queue = InMemoryJobQueue()
    left_running = queue.enqueue("load_company", "ACME", {})
    queued = queue.enqueue("load_company", "BETA", {})
    queue.claim(["load_company"])

    recovered = _collection_runner(queue, _does_nothing).recover_interrupted()

    assert recovered == 1
    failed = queue.get(left_running.id)
    assert (failed.status, failed.error) == ("failed", "interrupted by a restart")
    assert queue.get(queued.id).status == "queued"


def test_recovery_hands_the_interrupted_jobs_on():
    queue = InMemoryJobQueue()
    load = queue.enqueue("load_company", "ACME", {})
    run = queue.enqueue("agent_run", "ACME", {"run_id": 7})
    queue.enqueue("load_company", "BETA", {})
    queue.claim(["load_company"])
    queue.claim(["agent_run"])
    handed = []

    JobRunner(queue, COLLECTION_KINDS, {}, on_interrupted=handed.extend).recover_interrupted()

    assert handed == [queue.get(load.id), queue.get(run.id)]
    assert {job.error for job in handed} == {"interrupted by a restart"}


def test_the_next_job_is_worked_with_the_handler_of_its_kind():
    queue = InMemoryJobQueue()
    job = queue.enqueue("refresh_company", "ACME", {})
    received = []

    worked = _collection_runner(queue, lambda handed, note: received.append(handed)).work_next()

    assert worked is True
    assert [handed.id for handed in received] == [job.id]
    finished = queue.get(job.id)
    assert (finished.status, finished.error) == ("done", None)


def test_a_handlers_notes_are_the_jobs_progress():
    queue = InMemoryJobQueue()
    job = queue.enqueue("load_company", "ACME", {})
    progress_seen = []

    def handler(handed, note):
        note("collecting statements")
        progress_seen.append(queue.get(handed.id).progress)
        note("collecting documents and insider transactions")

    _collection_runner(queue, handler).work_next()

    assert progress_seen == ["collecting statements"]
    assert queue.get(job.id).progress == "collecting documents and insider transactions"


def test_no_job_waiting_is_reported():
    assert _collection_runner(InMemoryJobQueue(), _does_nothing).work_next() is False


def test_a_handler_that_gives_a_reason_fails_the_job_with_it():
    queue = InMemoryJobQueue()
    job = queue.enqueue("load_company", "ACME", {})

    _collection_runner(queue, _raising(JobFailed("the SEC is down"))).work_next()

    failed = queue.get(job.id)
    assert (failed.status, failed.error) == ("failed", "the SEC is down")


def test_a_handler_that_breaks_fails_the_job_as_an_internal_error():
    queue = InMemoryJobQueue()
    job = queue.enqueue("load_company", "ACME", {})

    worked = _collection_runner(queue, _raising(RuntimeError("boom"))).work_next()

    assert worked is True
    failed = queue.get(job.id)
    assert (failed.status, failed.error) == ("failed", "internal error: RuntimeError: boom")


def test_a_kind_without_a_handler_fails_the_job():
    queue = InMemoryJobQueue()
    job = queue.enqueue("agent_run", "ACME", {})

    worked = JobRunner(queue, ("agent_run",), {}).work_next()

    assert worked is True
    failed = queue.get(job.id)
    assert (failed.status, failed.error) == ("failed", "no handler for agent_run")


def test_a_runner_takes_only_its_kinds():
    queue = InMemoryJobQueue()
    job = queue.enqueue("agent_run", "ACME", {})

    worked = _collection_runner(queue, _does_nothing).work_next()

    assert worked is False
    assert queue.get(job.id).status == "queued"

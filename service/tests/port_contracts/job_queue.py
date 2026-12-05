import pytest

LOAD = "load_company"
REFRESH = "refresh_company"
ALFA = "ALFA"
BRAV = "BRAV"
PAYLOAD = {"asked_by": "contract"}


def _ended(queue, status, error=None):
    job = queue.enqueue(LOAD, ALFA, PAYLOAD)
    queue.claim([LOAD])
    queue.finish(job.id, status, error)
    return job


def test_a_new_job_is_queued_with_nothing_else_set(queue):
    job = queue.enqueue(LOAD, ALFA, PAYLOAD)

    assert (job.kind, job.company, job.payload, job.status) == (LOAD, ALFA, PAYLOAD, "queued")
    assert job.created_at is not None
    assert (job.progress, job.error, job.started_at, job.finished_at) == (None, None, None, None)
    assert queue.get(job.id) == job


def test_enqueue_always_adds_a_job(queue):
    first = queue.enqueue(LOAD, ALFA, PAYLOAD)
    second = queue.enqueue(LOAD, ALFA, PAYLOAD)

    assert first.id != second.id
    assert [job.id for job in queue.waiting(ALFA)] == [first.id, second.id]


@pytest.mark.parametrize("before_asking_again", [lambda queue: None, lambda queue: queue.claim([LOAD])],
                         ids=["queued", "claimed"])
def test_enqueue_unless_waiting_returns_the_job_already_waiting(queue, before_asking_again):
    first = queue.enqueue_unless_waiting(LOAD, ALFA, PAYLOAD)
    before_asking_again(queue)

    again = queue.enqueue_unless_waiting(LOAD, ALFA, PAYLOAD)

    assert again.id == first.id
    assert [job.id for job in queue.waiting(ALFA)] == [first.id]


@pytest.mark.parametrize(("status", "error"), [("done", None), ("failed", "the SEC did not answer")])
def test_enqueue_unless_waiting_adds_a_job_once_the_earlier_one_has_ended(queue, status, error):
    earlier = _ended(queue, status, error)

    added = queue.enqueue_unless_waiting(LOAD, ALFA, PAYLOAD)

    assert added.id != earlier.id
    assert added.status == "queued"


def test_enqueue_unless_waiting_tells_kinds_and_companies_apart(queue):
    load = queue.enqueue_unless_waiting(LOAD, ALFA, PAYLOAD)

    refresh = queue.enqueue_unless_waiting(REFRESH, ALFA, PAYLOAD)
    other_company = queue.enqueue_unless_waiting(LOAD, BRAV, PAYLOAD)

    assert len({load.id, refresh.id, other_company.id}) == 3


def test_two_claims_never_return_the_same_job(queue):
    queued = {queue.enqueue(LOAD, ALFA, PAYLOAD).id, queue.enqueue(LOAD, BRAV, PAYLOAD).id}

    first, second, third = (queue.claim([LOAD]) for _ in range(3))

    assert {first.id, second.id} == queued
    assert third is None


def test_claim_gives_the_oldest_job_of_the_kinds_asked_for(queue):
    oldest_load = queue.enqueue(LOAD, ALFA, PAYLOAD)
    refresh = queue.enqueue(REFRESH, ALFA, PAYLOAD)
    queue.enqueue(LOAD, BRAV, PAYLOAD)

    claimed_refresh = queue.claim([REFRESH])
    claimed_load = queue.claim([LOAD])

    assert claimed_refresh.id == refresh.id
    assert claimed_load.id == oldest_load.id


@pytest.mark.parametrize("kinds", [[], ["agent_run"]], ids=["no kinds", "a kind with no queued job"])
def test_claim_gives_nothing_when_no_queued_job_is_of_the_kinds_asked_for(queue, kinds):
    queue.enqueue(LOAD, ALFA, PAYLOAD)

    assert queue.claim(kinds) is None


def test_a_claimed_job_is_running_and_has_its_start(queue):
    queue.enqueue(LOAD, ALFA, PAYLOAD)

    claimed = queue.claim([LOAD])

    assert claimed.status == "running"
    assert claimed.started_at is not None
    assert queue.get(claimed.id) == claimed


def test_a_note_is_the_progress_and_the_last_one_stays(queue):
    job = queue.enqueue(LOAD, ALFA, PAYLOAD)
    queue.claim([LOAD])
    queue.note(job.id, "collecting statements")
    queue.note(job.id, "collecting documents and insider transactions")
    noted = queue.get(job.id).progress

    queue.finish(job.id, "done")

    assert noted == "collecting documents and insider transactions"
    assert queue.get(job.id).progress == "collecting documents and insider transactions"


@pytest.mark.parametrize(("status", "error"), [("done", None), ("failed", "the SEC did not answer")])
def test_finishing_sets_the_status_the_error_and_the_end(queue, status, error):
    job = queue.enqueue(LOAD, ALFA, PAYLOAD)
    queue.claim([LOAD])

    queue.finish(job.id, status, error)

    finished = queue.get(job.id)
    assert (finished.status, finished.error) == (status, error)
    assert finished.finished_at is not None


def test_a_job_that_ended_is_not_changed_by_a_note_or_a_finish(queue):
    job = _ended(queue, "failed", "first")
    ended = queue.get(job.id)

    queue.note(job.id, "too late")
    queue.finish(job.id, "done")

    assert queue.get(job.id) == ended


def test_a_queued_job_is_not_changed_by_a_note_or_a_finish(queue):
    job = queue.enqueue(LOAD, ALFA, PAYLOAD)

    queue.note(job.id, "too early")
    queue.finish(job.id, "done")

    assert queue.get(job.id) == job


def test_fail_running_fails_every_running_job_and_leaves_the_others(queue):
    running = queue.enqueue(LOAD, ALFA, PAYLOAD)
    queue.claim([LOAD])
    done = _ended(queue, "done")
    done_before = queue.get(done.id)
    queued = queue.enqueue(REFRESH, BRAV, PAYLOAD)

    failed = queue.fail_running("the worker stopped")

    assert [job.id for job in failed] == [running.id]
    assert (failed[0].status, failed[0].error) == ("failed", "the worker stopped")
    assert failed[0].finished_at is not None
    assert queue.get(running.id) == failed[0]
    assert queue.get(done.id) == done_before
    assert queue.get(queued.id) == queued


def test_get_returns_none_for_an_unknown_job(queue):
    assert queue.get(999_999) is None


def test_the_payload_comes_back_as_it_was_given(queue):
    payload = {"peers": ["ALFA", "BRAV"], "asked": {"by": "owner", "times": 2, "urgent": True, "note": None}}

    job = queue.enqueue(LOAD, ALFA, payload)

    assert job.payload == payload
    assert queue.get(job.id).payload == payload

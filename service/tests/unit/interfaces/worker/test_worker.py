import logging
import threading

import pytest

from solidus.interfaces.worker.facade import run_worker
from solidus.interfaces.worker.loop import work_until_stopped
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import COLLECTION_KINDS

from fakes import InMemoryJobQueue

WAIT_SECONDS = 5


@pytest.fixture(autouse=True)
def short_idle_wait(monkeypatch):
    monkeypatch.setattr("solidus.interfaces.worker.loop.IDLE_WAIT_SECONDS", 0.01)


class FinishSignallingQueue(InMemoryJobQueue):
    def __init__(self) -> None:
        super().__init__()
        self._finished: dict[int, threading.Event] = {}

    def finished(self, job_id: int) -> threading.Event:
        return self._finished.setdefault(job_id, threading.Event())

    def finish(self, job_id, status, error=None) -> None:
        super().finish(job_id, status, error)
        self.finished(job_id).set()


def _start(target, *arguments) -> threading.Thread:
    thread = threading.Thread(target=target, args=arguments, daemon=True)
    thread.start()
    return thread


def _finish_within_the_wait(thread: threading.Thread) -> None:
    thread.join(WAIT_SECONDS)
    assert not thread.is_alive()


def test_a_failing_job_does_not_stop_the_loop():
    queue = InMemoryJobQueue()
    breaking, returning, stopping = (queue.enqueue("load_company", ticker, {}) for ticker in ("ACME", "BETA", "GAMMA"))
    stop = threading.Event()

    def handler(job, note):
        if job.id == breaking.id:
            raise RuntimeError("boom")
        if job.id == stopping.id:
            stop.set()

    lane = JobRunner(queue, COLLECTION_KINDS, {kind: handler for kind in COLLECTION_KINDS})

    _finish_within_the_wait(_start(work_until_stopped, lane, stop))

    failed = queue.get(breaking.id)
    assert (failed.status, failed.error) == ("failed", "internal error: RuntimeError: boom")
    assert [queue.get(job.id).status for job in (returning, stopping)] == ["done", "done"]


class LaneThatBreaksOnce:
    def __init__(self, stop: threading.Event) -> None:
        self._stop = stop
        self._answers = iter([self._break, lambda: False, self._stop_the_loop])

    def recover_interrupted(self) -> int:
        return 0

    def work_next(self) -> bool:
        return next(self._answers)()

    @staticmethod
    def _break() -> bool:
        raise RuntimeError("the queue is unreachable")

    def _stop_the_loop(self) -> bool:
        self._stop.set()
        return False


def test_an_error_while_asking_for_a_job_does_not_stop_the_loop(caplog):
    stop = threading.Event()
    caplog.set_level(logging.ERROR, logger="solidus.interfaces.worker.loop")

    _finish_within_the_wait(_start(work_until_stopped, LaneThatBreaksOnce(stop), stop))

    logged = [record for record in caplog.records if record.name == "solidus.interfaces.worker.loop"]
    assert len(logged) == 1
    assert str(logged[0].exc_info[1]) == "the queue is unreachable"


def test_the_worker_recovers_first_and_works_every_lane():
    queue = FinishSignallingQueue()
    left_running = queue.enqueue("load_company", "ACME", {})
    queue.claim(["load_company"])
    collection_job = queue.enqueue("refresh_company", "BETA", {})
    agent_job = queue.enqueue("agent_run", "GAMMA", {})
    collection_lane = JobRunner(queue, COLLECTION_KINDS, {kind: lambda job, note: None for kind in COLLECTION_KINDS})
    agent_lane = JobRunner(queue, ("agent_run",), {"agent_run": lambda job, note: None})
    stop = threading.Event()

    worker = _start(run_worker, [collection_lane, agent_lane], stop)
    both_worked = all(queue.finished(job.id).wait(WAIT_SECONDS) for job in (collection_job, agent_job))
    stop.set()
    _finish_within_the_wait(worker)

    assert both_worked
    interrupted = queue.get(left_running.id)
    assert (interrupted.status, interrupted.error) == ("failed", "interrupted by a restart")
    assert [queue.get(job.id).status for job in (collection_job, agent_job)] == ["done", "done"]

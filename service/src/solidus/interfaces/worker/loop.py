import logging
import threading
from collections.abc import Sequence

from solidus.jobs.ports.facade import JobOperations

IDLE_WAIT_SECONDS = 1.0

_log = logging.getLogger(__name__)


def work_until_stopped(lane: JobOperations, stop: threading.Event) -> None:
    while not stop.is_set():
        if not _worked_a_job(lane):
            stop.wait(IDLE_WAIT_SECONDS)


def run_worker(lanes: Sequence[JobOperations], stop: threading.Event) -> None:
    lanes[0].recover_interrupted()
    for lane in lanes:
        threading.Thread(target=work_until_stopped, args=(lane, stop), daemon=True).start()
    stop.wait()


def _worked_a_job(lane: JobOperations) -> bool:
    try:
        return lane.work_next()
    except Exception:
        _log.exception("the worker could not work the next job")
        return False

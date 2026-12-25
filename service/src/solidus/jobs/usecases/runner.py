from collections.abc import Callable, Collection, Mapping, Sequence

from solidus.jobs.ports.facade import JobHandler, JobWork
from solidus.kernel.facade import Job, JobFailed, JobKind

INTERRUPTED = "interrupted by a restart"


class JobRunner:
    def __init__(self, queue: JobWork, kinds: Collection[JobKind], handlers: Mapping[JobKind, JobHandler],
                 on_interrupted: Callable[[Sequence[Job]], None] | None = None) -> None:
        self._queue = queue
        self._kinds = tuple(kinds)
        self._handlers = dict(handlers)
        self._on_interrupted = on_interrupted

    def recover_interrupted(self) -> int:
        interrupted = self._queue.fail_running(INTERRUPTED)
        if self._on_interrupted is not None:
            self._on_interrupted(interrupted)
        return len(interrupted)

    def work_next(self) -> bool:
        job = self._queue.claim(self._kinds)
        if job is None:
            return False
        handler = self._handlers.get(job.kind)
        if handler is None:
            self._queue.finish(job.id, "failed", f"no handler for {job.kind}")
            return True
        self._run(handler, job)
        return True

    def _run(self, handler: JobHandler, job: Job) -> None:
        try:
            handler(job, lambda progress: self._queue.note(job.id, progress))
        except JobFailed as error:
            self._queue.finish(job.id, "failed", str(error))
        except Exception as error:
            self._queue.finish(job.id, "failed", f"internal error: {type(error).__name__}: {error}")
        else:
            self._queue.finish(job.id, "done")

import threading
from collections.abc import Sequence

from solidus.runs.ports.facade import ModelUsage, Run, RunStore
from solidus.runs.usecases.facade import summed


class RunSpend:
    """What a run has used: what it held when this execution started, and what each step reports from its thread."""

    def __init__(self, runs: RunStore, run: Run) -> None:
        self._runs = runs
        self._run = run
        self._lock = threading.Lock()
        self._steps: dict[str, tuple[Sequence[ModelUsage], float]] = {}

    @property
    def left_usd(self) -> float:
        with self._lock:
            return self._run.budget_usd - self._total_usd()

    @property
    def at_budget(self) -> bool:
        with self._lock:
            return self._total_usd() >= self._run.budget_usd

    def report(self, step: str, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        """Takes the step's totals so far, and stores the run's."""
        with self._lock:
            self._steps[step] = (usage, estimated_usd)
            reported = [each for usage, _ in self._steps.values() for each in usage]
            self._runs.set_usage(self._run.id, summed([*self._run.usage, *reported]), self._total_usd())

    def of(self, step: str) -> tuple[Sequence[ModelUsage], float]:
        with self._lock:
            return self._steps.get(step, ((), 0.0))

    def _total_usd(self) -> float:
        return self._run.estimated_usd + sum(usd for _, usd in self._steps.values())

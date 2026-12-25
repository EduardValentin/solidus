from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class RunCaller:
    run_id: int
    step: str


calling_run: ContextVar[RunCaller | None] = ContextVar("calling_run", default=None)

from collections.abc import Callable
from dataclasses import dataclass

from solidus.threads.ports.facade import QuestionScope, ThreadStore


@dataclass(frozen=True)
class Resume:
    conversation: str
    input: str


@dataclass(frozen=True)
class ThreadPorts:
    store: ThreadStore
    start_reply: Callable[[str, str, QuestionScope, Resume | None], dict]
    """Company, standalone input, question scope and optional continuation; the started run, as `run` answers it."""
    run_of: Callable[[int], dict]
    runs_started_by: Callable[[int], list[dict]]
    """`run_id`, `kind` and `status_label` of each."""
    active_runs: Callable[[str], set[int]]
    """The company's runs that wait or work."""
    company_header: Callable[[str], str | None]
    """None when the company is not loaded."""
    is_loaded: Callable[[str], bool]

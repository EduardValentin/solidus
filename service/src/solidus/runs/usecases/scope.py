from contextlib import closing

from solidus.collection.ports.facade import Storage
from solidus.kernel.facade import ticker_symbol
from solidus.runs.ports.facade import OutsideRunScope, Run, RunRefused, RunStore
from solidus.runs.usecases.run_ports import require_run

MOST_FINDINGS = 50
LONGEST_FINDING = 500


class RunScope:
    """What the tools called from a run may write: the run's company, the peers linked to it now, and the findings of
    the calling step."""

    def __init__(self, runs: RunStore, storage: Storage) -> None:
        self._runs = runs
        self._storage = storage

    def allow_write(self, *, run_id: int, step: str, company: str) -> None:
        run = self._running(run_id)
        ticker = ticker_symbol(company)
        if ticker == run.company:
            return
        with closing(self._storage.open_read_only()) as reader:
            peers = reader.peers(run.company)
        if ticker not in peers:
            raise OutsideRunScope(f"run {run_id} works on {run.company} and may write only to it and its linked peers "
                                  f"({', '.join(peers) or 'none'}); {ticker} is neither")

    def report_findings(self, *, run_id: int, step: str, findings: list[str]) -> dict:
        self._running(run_id)
        if not _are_sentences(findings):
            raise RunRefused([f"findings must be a list of at most {MOST_FINDINGS} sentences, "
                              f"each of at most {LONGEST_FINDING} characters"])
        self._runs.set_findings(run_id, step, findings)
        self._runs.add_event(run_id, step, "findings", {"findings": findings})
        return {"recorded": len(findings)}

    def _running(self, run_id: int) -> Run:
        run = require_run(self._runs, run_id)
        if run.status != "running":
            raise OutsideRunScope(f"run {run_id} is not running, so its tools no longer write")
        return run


def _are_sentences(findings: object) -> bool:
    return isinstance(findings, list) and len(findings) <= MOST_FINDINGS and all(
        isinstance(each, str) and each.strip() and len(each) <= LONGEST_FINDING for each in findings)

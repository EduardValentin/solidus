from contextlib import closing

from solidus.collection.ports.facade import Storage
from solidus.kernel.facade import ticker_symbol
from solidus.runs.ports.facade import OutsideRunScope, RunStore
from solidus.runs.usecases.run_ports import require_run


class RunScope:
    """What the tools called from a run may write: the run's company and the peers linked to it now."""

    def __init__(self, runs: RunStore, storage: Storage) -> None:
        self._runs = runs
        self._storage = storage

    def allow_write(self, *, run_id: int, step: str, company: str) -> None:
        run = require_run(self._runs, run_id)
        if run.status != "running":
            raise OutsideRunScope(f"run {run_id} is not running, so its tools no longer write")
        ticker = ticker_symbol(company)
        if ticker == run.company:
            return
        with closing(self._storage.open_read_only()) as reader:
            peers = reader.peers(run.company)
        if ticker not in peers:
            raise OutsideRunScope(f"run {run_id} works on {run.company} and may write only to it and its linked peers "
                                  f"({', '.join(peers) or 'none'}); {ticker} is neither")

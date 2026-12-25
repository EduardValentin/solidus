import threading
from collections.abc import Mapping
from contextlib import closing

from solidus.kernel.facade import calling_run, InvalidTicker, KnownCompany, ticker_symbol
from solidus.runs.ports.facade import CONTINUABLE_STATUSES, Run, RunKind, RunRefused
from solidus.runs.usecases.answers import ESTIMATE_NOTES, event_answer, run_answer
from solidus.runs.usecases.run_ports import require_run, RunPorts
from solidus.runs.usecases.usage_report import usage_report

MOST_RUNS = 100
MOST_EVENTS = 500
OWNERS_KIND = "single_agent"


class RunService:
    def __init__(self, ports: RunPorts) -> None:
        self._ports = ports
        self._runs = ports.runs
        self._kinds = {kind.kind: kind for kind in ports.kinds}
        # Tool calls of one run can arrive in parallel; this process serves them all
        self._starting = threading.Lock()

    def start_run(self, *, kind: str, company: str, request: dict, budget_usd: float | None) -> dict:
        run_kind = self._kinds.get(kind)
        if budget_usd is None and run_kind is not None:
            budget_usd = self._default_budget(run_kind)
        caller = calling_run.get()
        started_by = None if caller is None else caller.run_id
        with self._starting:
            reasons = self._refusals(kind, company, request, budget_usd) + self._caller_refusals(kind, started_by)
            if reasons:
                raise RunRefused(reasons)
            run = self._runs.create(kind, ticker_symbol(company), request, budget_usd, started_by)
        self._queue(run)
        return self._answer(run)

    def run(self, *, run_id: int) -> dict:
        return self._answer(require_run(self._runs, run_id))

    def list_runs(self, *, company: str | None, kind: str | None, active: bool, limit: int, offset: int) -> dict:
        ticker = None if company is None else ticker_symbol(company)
        runs, more = self._runs.list(ticker, kind, active, min(max(limit, 1), MOST_RUNS), max(offset, 0))
        return {"runs": [self._answer(run) for run in runs], "more": more}

    def list_run_kinds(self) -> dict:
        return {
            "kinds": [{"kind": kind.kind, "default_budget_usd": self._default_budget(kind)}
                      for kind in self._ports.kinds],
            "budget_limit_usd": self._ports.budget_limit_usd,
        }

    def run_events(self, *, run_id: int, after: int, limit: int) -> dict:
        require_run(self._runs, run_id)
        events, more = self._runs.events(run_id, max(after, 0), min(max(limit, 1), MOST_EVENTS))
        return {"events": [event_answer(event) for event in events], "more": more}

    def cancel_run(self, *, run_id: int) -> dict:
        require_run(self._runs, run_id)
        self._runs.request_cancel(run_id)
        # Read after the request: a worker that starts the run from here on finds it cancelled
        if require_run(self._runs, run_id).status == "queued":
            self._runs.finish(run_id, "cancelled", None, None, None)
        return self.run(run_id=run_id)

    def read_usage(self, *, company: str | None = None, limit: int = 50, offset: int = 0) -> dict:
        reasons = []
        if not 1 <= limit <= MOST_RUNS:
            reasons.append(f"limit must be between 1 and {MOST_RUNS}")
        if offset < 0:
            reasons.append("offset must be 0 or more")
        ticker = None
        if company is not None:
            try:
                ticker = ticker_symbol(company)
            except InvalidTicker as refused:
                reasons.append(str(refused))
            else:
                if self._known_company(ticker) is None:
                    reasons.append(f"{ticker} is not a company the service knows; list them with list_companies")
        if reasons:
            raise RunRefused(reasons)
        report = usage_report(self._runs.usage_rows(ticker), limit, offset, ESTIMATE_NOTES[self._ports.agent_auth])
        return {"company": ticker, **report}

    def continue_run(self, *, run_id: int, budget_usd: float | None) -> dict:
        run = require_run(self._runs, run_id)
        reason = self._continue_refusal(run, budget_usd)
        if reason is not None:
            raise RunRefused([reason])
        budget = run.budget_usd if budget_usd is None else run.estimated_usd + budget_usd
        self._runs.reopen(run_id, budget)
        # Before the job: a worker may take that at once, and its events come after this one
        self._runs.add_event(run_id, None, "run_continued", {"budget_usd": budget})
        self._queue(run)
        return self.run(run_id=run_id)

    def _queue(self, run: Run) -> None:
        job = self._ports.jobs.enqueue("agent_run", run.company, {"run_id": run.id})
        self._runs.attach_job(run.id, job.id)

    def _continue_refusal(self, run: Run, budget_usd: float | None) -> str | None:
        limit = self._ports.budget_limit_usd
        if run.status not in CONTINUABLE_STATUSES:
            return f"run {run.id} is {run.status}; only a failed, cancelled or budget-reached run can be continued"
        if budget_usd is None:
            if run.status == "budget_reached" or run.estimated_usd >= run.budget_usd:
                return (f"run {run.id} ended at its budget of ${run.budget_usd:g}; "
                        "pass budget_usd, the further amount it may use")
        elif not (budget_usd > 0 and run.estimated_usd + budget_usd <= limit):
            return (f"budget_usd must be above 0, and the run's budget at most {limit:g}, "
                    "the limit set by RESEARCH_RUN_BUDGET_USD")
        return None

    def _answer(self, run: Run) -> dict:
        return run_answer(self._runs, run, self._ports.agent_auth)

    def _default_budget(self, kind: RunKind) -> float:
        return min(kind.default_budget_usd, self._ports.budget_limit_usd)

    def _refusals(self, kind: str, company: str, request: Mapping[str, object], budget_usd: float | None) -> list[str]:
        limit = self._ports.budget_limit_usd
        reasons = []
        if kind not in self._kinds:
            reasons.append(f"kind {kind} is not a kind of run; use one of {', '.join(self._kinds)}")
        reasons += self._company_refusals(company)
        if budget_usd is not None and not 0 < budget_usd <= limit:
            reasons.append(f"budget_usd must be above 0 and at most {limit:g}, "
                           "the limit set by RESEARCH_RUN_BUDGET_USD")
        if kind in self._kinds:
            reasons += self._kinds[kind].refusals(company.upper(), request)
        return reasons

    def _caller_refusals(self, kind: str, caller: int | None) -> list[str]:
        if caller is None:
            return []
        reasons = []
        if kind == OWNERS_KIND:
            others = ", ".join(each for each in self._kinds if each != OWNERS_KIND)
            instead = f"use one of {others}" if others else "no other kind of run exists yet"
            reasons.append(f"an agent cannot start a {OWNERS_KIND} run; {instead}")
        reasons += [f"this reply already started run {run.id}; the owner asks again in a new message"
                    for run in self._runs.started_by(caller)[:1]]
        return reasons

    def _known_company(self, ticker: str) -> KnownCompany | None:
        with closing(self._ports.storage.open_read_only()) as reader:
            return reader.known_company(ticker)

    def _company_refusals(self, company: str) -> list[str]:
        try:
            ticker = ticker_symbol(company)
        except InvalidTicker as refused:
            return [str(refused)]
        known = self._known_company(ticker)
        if known is None or known.loaded_at is None:
            return [f"{ticker} is not loaded; load it with request_load first"]
        return []

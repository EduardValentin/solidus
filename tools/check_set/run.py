"""Researches the companies of the check set on a running stack and writes one result file."""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from check_set.client import Client, Lost, Refused, Send, http_send
from check_set.compare import FORMAT, ROOT
from check_set.measures import company_result

COMPANIES: dict[str, list[str]] = json.loads(Path(__file__).with_name("companies.json").read_text())
RESULTS = ROOT / ".raw" / "check-set"
AGENTS = ROOT / "service" / "agents"
DEFAULT_BUDGET_USD = 25.0
RUN_POLL_SECONDS = 30
JOB_POLL_SECONDS = 2
LOAD_LIMIT = timedelta(minutes=30)
ACTIVE_RUN = ("queued", "running")
ENDED_JOB = ("done", "failed", "cancelled")


def main(argv: list[str], send: Send = http_send, sleep: Callable[[float], None] = time.sleep,
         now: Callable[[], datetime] = lambda: datetime.now(UTC), results: Path = RESULTS) -> int:
    parser = argparse.ArgumentParser(prog="check_set.run", description=__doc__)
    parser.add_argument("--base-url", required=True, help="the stack's address, the part before /api")
    parser.add_argument("--confirm", action="store_true", help="start the research")
    parser.add_argument("--company", action="append", help=f"one of {', '.join(COMPANIES)}; repeatable")
    parser.add_argument("--budget", type=float, help="estimated dollars a company may use")
    arguments = parser.parse_args(argv)
    base_url = arguments.base_url.rstrip("/")
    unknown = [ticker for ticker in arguments.company or [] if ticker not in COMPANIES]
    if unknown:
        return _refused(f"--company {unknown[0]} is not in the check set; use one of {', '.join(COMPANIES)}")
    tickers = [ticker for ticker in COMPANIES if ticker in (arguments.company or COMPANIES)]
    cost = _cost_sentence(tickers, base_url, arguments.budget)
    if not arguments.confirm:
        return _refused(f"{cost}; add --confirm to start")
    client = Client(base_url, send, sleep)
    if not client.healthy():
        return _refused(f"{base_url} does not answer at /api/health")
    print(cost, flush=True)
    return _research(client, tickers, arguments.budget, sleep, now, results)


def _research(client: Client, tickers: list[str], budget_usd: float | None,
              sleep: Callable[[float], None], now: Callable[[], datetime], results: Path) -> int:
    started = now()
    commit = _commit()
    path = results / f"{started:%Y%m%dT%H%M%SZ}-{commit}.json"
    content = {"format": FORMAT, "started_at": started.isoformat(), "finished_at": None, "base_url": client.base_url,
               "commit": commit, "agent_files": _agent_files(), "companies": {}}
    for ticker in tickers:
        try:
            content["companies"][ticker] = _company(client, ticker, budget_usd, sleep, now)
        except Lost as error:
            print(error, file=sys.stderr)
            return 1
        content["finished_at"] = now().isoformat()
        results.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content, indent=2) + "\n")
        print(f"{ticker}: {content['companies'][ticker]['status']}, written to {path}", flush=True)
    return 0


def _company(client: Client, ticker: str, budget_usd: float | None,
             sleep: Callable[[float], None], now: Callable[[], datetime]) -> dict:
    peers = COMPANIES[ticker]
    run_id = None
    try:
        _ensure_loaded(client, ticker, sleep, now)
        run_id = client.start_run(ticker, peers, budget_usd)["id"]
        run = _followed(client, run_id, ticker, sleep)
        return company_result(run, {"items": client.research(ticker)}, peers)
    except Refused as error:
        return _unmeasured(peers, str(error), run_id)


def _ensure_loaded(client: Client, ticker: str, sleep: Callable[[float], None], now: Callable[[], datetime]) -> None:
    company = client.company(ticker)
    if company is not None and company["loaded_at"] is not None:
        return
    job = client.load(ticker)
    deadline = now() + LOAD_LIMIT
    reported = None
    while job["status"] not in ENDED_JOB:
        if now() >= deadline:
            raise Refused(f"the load of {ticker} did not end in {LOAD_LIMIT.seconds // 60} minutes")
        state = f"{ticker} load: {job['progress'] or job['status']}"
        if state != reported:
            print(state, flush=True)
            reported = state
        sleep(JOB_POLL_SECONDS)
        job = client.job(job["id"])
    if job["status"] != "done":
        raise Refused(f"the load of {ticker} {job['status']}: {job['error']}")


def _followed(client: Client, run_id: int, ticker: str, sleep: Callable[[float], None]) -> dict:
    print(f"{ticker}: run {run_id}", flush=True)
    seen: dict[str, str] = {}
    while True:
        run = client.run(run_id)
        for step in run["steps"]:
            if seen.get(step["key"]) != step["status"]:
                seen[step["key"]] = step["status"]
                print(f"{ticker} {step['key']}: {step['status']}", flush=True)
        if run["status"] not in ACTIVE_RUN:
            return run
        sleep(RUN_POLL_SECONDS)


def _unmeasured(peers: list[str], error: str, run_id: int | None) -> dict:
    return {"peers": peers, "run_id": run_id, "status": "failed", "error": error, "duration_seconds": None,
            "usage": [], "estimated_usd": None, "sections": {}, "review_findings_by_rule": {},
            "stored_findings_by_rule": {}, "judgments": {}}


def _cost_sentence(tickers: list[str], base_url: str, budget_usd: float | None) -> str:
    names = tickers[0] if len(tickers) == 1 else f"{', '.join(tickers[:-1])} and {tickers[-1]}"
    most = (DEFAULT_BUDGET_USD if budget_usd is None else budget_usd) * len(tickers)
    return (f"this researches {names} again on {base_url}, replaces their sections and judgments, "
            f"and may use up to {most:g} estimated dollars")


def _commit() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()


def _agent_files() -> dict[str, str]:
    return {path.relative_to(AGENTS).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(AGENTS.rglob("*.md"))}


def _refused(sentence: str) -> int:
    print(sentence, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

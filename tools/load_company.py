"""Loads one company through the running API and waits for its job to end."""
import json
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ENDED = ("done", "failed", "cancelled")
POLL_SECONDS = 2
LIMIT_SECONDS = 30 * 60
REQUEST_SECONDS = 60


def call(url: str, method: str = "GET") -> dict:
    with urlopen(Request(url, method=method), timeout=REQUEST_SECONDS) as response:
        return json.load(response)


def followed(base_url: str, job: dict) -> dict:
    deadline = time.monotonic() + LIMIT_SECONDS
    reported = None
    while job["status"] not in ENDED and time.monotonic() < deadline:
        state = f"{job['status']}: {job['progress'] or 'waiting'}"
        if state != reported:
            print(state, file=sys.stderr)
            reported = state
        time.sleep(POLL_SECONDS)
        job = call(f"{base_url}/api/jobs/{job['id']}")
    return job


def main(argv: list[str]) -> int:
    base_url, ticker = argv
    try:
        job = followed(base_url, call(f"{base_url}/api/companies/{quote(ticker, safe='')}/load", "POST"))
    except HTTPError as error:
        print(f"refused ({error.code}): {error.read().decode(errors='replace')}", file=sys.stderr)
        return 1
    except (URLError, OSError) as error:
        print(f"no answer from {base_url} ({error}); run `make up`", file=sys.stderr)
        return 1
    print(json.dumps(job, indent=2))
    return 0 if job["status"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

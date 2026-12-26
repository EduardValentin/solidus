"""The requests the check set sends to a running stack. A read is tried again; a POST is sent once."""
from collections.abc import Callable
from urllib.parse import quote

import httpx

Send = Callable[[str, str, dict | None], tuple[int, object]]
REQUEST_SECONDS = 60
RETRY_SECONDS = 30
READ_ATTEMPTS = 20
RESEARCH_PAGE = 100


class NoAnswer(Exception):
    pass


class Refused(Exception):
    pass


class Lost(Exception):
    """The stack stopped answering, so the command cannot go on."""


def http_send(method: str, url: str, body: dict | None = None) -> tuple[int, object]:
    try:
        response = httpx.request(method, url, json=body, timeout=REQUEST_SECONDS)
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        raise NoAnswer(str(error)) from error
    try:
        return response.status_code, response.json()
    except ValueError:
        return response.status_code, {"error": response.text}


class Client:
    def __init__(self, base_url: str, send: Send, sleep: Callable[[float], None]):
        self.base_url = base_url
        self._send = send
        self._sleep = sleep

    def healthy(self) -> bool:
        try:
            status, body = self._send("GET", f"{self.base_url}/api/health", None)
        except NoAnswer:
            return False
        return status == 200 and body == {"status": "ok"}

    def company(self, ticker: str) -> dict | None:
        """None when the service does not know the company."""
        status, body = self._read(_company_path(ticker))
        return None if status == 404 else _accepted(status, body, _company_path(ticker))

    def load(self, ticker: str) -> dict:
        return self._post(f"{_company_path(ticker)}/load")

    def job(self, job_id: int) -> dict:
        return self._get(f"/api/jobs/{job_id}")

    def start_run(self, ticker: str, peers: list[str], budget_usd: float | None) -> dict:
        return self._post("/api/runs", {"kind": "research", "company": ticker, "request": {"peers": peers},
                                        "budget_usd": budget_usd})

    def run(self, run_id: int) -> dict:
        return self._get(f"/api/runs/{run_id}")

    def research(self, ticker: str) -> list[dict]:
        items = []
        while True:
            page = self._get(f"{_company_path(ticker)}/research?include_text=true&limit={RESEARCH_PAGE}"
                             f"&offset={len(items)}")
            items += page["items"]
            if not page["more"]:
                return items

    def _get(self, path: str) -> dict:
        return _accepted(*self._read(path), path)

    def _read(self, path: str) -> tuple[int, object]:
        for attempt in range(1, READ_ATTEMPTS + 1):
            try:
                status, body = self._send("GET", self.base_url + path, None)
            except NoAnswer as error:
                failure = str(error)
            else:
                if status < 500:
                    return status, body
                failure = f"it answered {status}"
            if attempt < READ_ATTEMPTS:
                self._sleep(RETRY_SECONDS)
        raise Lost(f"{self.base_url} did not answer {READ_ATTEMPTS} times in a row ({failure}); "
                   "check the stack, then run the companies that are not in the result file with --company")

    def _post(self, path: str, body: dict | None = None) -> dict:
        try:
            status, answer = self._send("POST", self.base_url + path, body)
        except NoAnswer as error:
            raise Lost(f"no answer to POST {path} ({error}); it may have started, "
                       f"so look at {self.base_url}/api/runs before you run the command again") from error
        return _accepted(status, answer, path)


def _company_path(ticker: str) -> str:
    return f"/api/companies/{quote(ticker, safe='')}"


def _accepted(status: int, body: object, path: str) -> dict:
    if status < 400:
        return body
    sentence = body.get("error") if isinstance(body, dict) else None
    raise Refused(sentence or f"{path} answered {status}")

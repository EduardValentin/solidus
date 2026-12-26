import json
import re
from datetime import UTC, datetime, timedelta

import pytest

from check_set.client import Client, NoAnswer
from check_set.run import DEFAULT_BUDGET_USD, main
from solidus.run_plans.plans.research import ResearchPlan

BASE_URL = "http://stack.test"


class FakeStack:
    """The routes the check set reads, as one function; `answers` replaces what a request gets, in turn."""

    def __init__(self, **companies):
        self.companies = companies
        self.answers = {}
        self.requests = []
        self.bodies = []
        self.time = datetime(2027, 1, 15, 10, 15, tzinfo=UTC)

    def send(self, method, url, body=None):
        request = f"{method} {url.removeprefix(BASE_URL).split('?')[0]}"
        self.requests.append(request)
        if body is not None:
            self.bodies.append(body)
        if self.answers.get(request):
            answer = self.answers[request].pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        return 200, self._answer(request, body)

    def sleep(self, seconds):
        self.time += timedelta(seconds=seconds)

    def _answer(self, request, body):
        if request == "GET /api/health":
            return {"status": "ok"}
        if request.endswith("/load"):
            return {"id": 9, "status": "queued", "progress": None, "error": None}
        if request == "GET /api/jobs/9":
            return {"id": 9, "status": "done", "progress": None, "error": None}
        if request == "POST /api/runs":
            return {"id": len(self.bodies), "status": "queued"}
        if request.startswith("GET /api/runs/"):
            return run_answer(int(request.rsplit("/", 1)[1]))
        if request.endswith("/research"):
            return {"items": [{"item": "section:business", "kind": "section", "state": "passed",
                               "level": None, "findings": []}], "more": 0}
        return {"loaded_at": self.companies.get(request.rsplit("/", 1)[1], "2027-01-14T00:00:00+00:00")}


def run_answer(run_id, status="completed", steps=()):
    return {"id": run_id, "status": status, "error": None, "usage": [], "estimated_usd": 1.5,
            "started_at": "2027-01-15T10:15:00+00:00", "finished_at": "2027-01-15T10:16:00+00:00",
            "steps": [{"key": key, "status": state, "findings": []} for key, state in steps]}


@pytest.fixture
def stack():
    return FakeStack()


@pytest.fixture
def run(stack, tmp_path):
    def command(*arguments, confirm=True):
        arguments = ["--base-url", BASE_URL, *arguments, *(["--confirm"] if confirm else [])]
        return main(arguments, send=stack.send, sleep=stack.sleep, now=lambda: stack.time, results=tmp_path)

    return command


def result(tmp_path):
    [file] = tmp_path.glob("*.json")
    return json.loads(file.read_text())


def test_nothing_starts_without_confirm(stack, run, tmp_path, capsys):
    assert run(confirm=False) == 2

    assert capsys.readouterr().err.strip() == (
        f"this researches NKE, COST and ADBE again on {BASE_URL}, replaces their sections and judgments, "
        "and may use up to 75 estimated dollars; add --confirm to start")
    assert stack.requests == []
    assert not list(tmp_path.iterdir())


def test_the_most_it_can_use_counts_only_the_chosen_companies_and_the_budget(run, capsys):
    run("--company", "COST", "--budget", "7.5", confirm=False)

    assert f"researches COST again on {BASE_URL}" in (err := capsys.readouterr().err)
    assert "up to 7.5 estimated dollars" in err


def test_the_default_budget_is_that_of_a_research_run():
    assert DEFAULT_BUDGET_USD == ResearchPlan.default_budget_usd


def test_a_company_outside_the_set_is_refused(stack, run, capsys):
    assert run("--company", "KO") == 2

    assert capsys.readouterr().err.strip() == "--company KO is not in the check set; use one of NKE, COST, ADBE"
    assert stack.requests == []


def test_a_stack_that_does_not_answer_is_refused(stack, run, capsys):
    stack.answers["GET /api/health"] = [NoAnswer("refused")]

    assert run() == 2

    assert f"{BASE_URL} does not answer at /api/health" in capsys.readouterr().err
    assert stack.requests == ["GET /api/health"]


@pytest.mark.parametrize("unknown", [True, False])
def test_a_company_not_loaded_is_loaded_first(stack, run, unknown):
    if unknown:
        stack.answers["GET /api/companies/NKE"] = [(404, {"error": "NKE is not known"})]
    else:
        stack.companies["NKE"] = None

    assert run("--company", "NKE") == 0

    assert stack.requests[1:5] == ["GET /api/companies/NKE", "POST /api/companies/NKE/load",
                                   "GET /api/jobs/9", "POST /api/runs"]


def test_each_company_gets_its_fixed_peers(stack, run, tmp_path):
    assert run() == 0

    assert [(body["kind"], body["company"], body["request"]["peers"], body["budget_usd"]) for body in stack.bodies] == [
        ("research", "NKE", ["LULU", "DECK"], None),
        ("research", "COST", ["WMT", "TGT", "BJ"], None),
        ("research", "ADBE", ["MSFT", "CRM", "INTU"], None)]
    assert result(tmp_path)["companies"]["COST"]["peers"] == ["WMT", "TGT", "BJ"]


def test_the_result_file_names_its_checkout(stack, run, tmp_path):
    run("--company", "NKE")

    written = result(tmp_path)
    assert written["format"] == 1 and written["base_url"] == BASE_URL
    assert re.fullmatch(r"[0-9a-f]{64}", written["agent_files"]["shared/writing-guide.md"])
    [file] = tmp_path.glob("*.json")
    assert file.name == f"20270115T101500Z-{written['commit']}.json"
    assert written["companies"]["NKE"]["sections"] == {"business": "at_once"}


def test_each_step_whose_status_changed_is_printed(stack, run, capsys):
    stack.answers["GET /api/runs/1"] = [
        (200, run_answer(1, "running", [("gather", "running")])),
        (200, run_answer(1, "running", [("gather", "running")])),
        (200, run_answer(1, "completed", [("gather", "done")]))]

    run("--company", "NKE")

    out = capsys.readouterr().out
    assert out.count("NKE gather: running") == 1
    assert out.count("NKE gather: done") == 1


def test_a_failed_run_is_recorded_and_the_next_company_starts(stack, run, tmp_path):
    stack.answers["GET /api/runs/1"] = [(200, {**run_answer(1, "budget_reached"), "error": "the budget is used up"})]

    assert run("--company", "NKE", "--company", "COST") == 0

    companies = result(tmp_path)["companies"]
    assert companies["NKE"]["status"] == "budget_reached"
    assert companies["NKE"]["sections"] == {"business": "at_once"}
    assert companies["COST"]["status"] == "completed"


@pytest.mark.parametrize(("request_", "answer", "sentence"), [
    ("POST /api/runs", (422, {"error": "a run is already active"}), "a run is already active"),
    ("POST /api/companies/NKE/load", (422, {"error": "no annual report"}), "no annual report"),
    ("GET /api/jobs/9", (200, {"id": 9, "status": "failed", "progress": None, "error": "SEC is down"}),
     "the load of NKE failed: SEC is down"),
])
def test_a_refused_company_is_recorded_as_failed_and_the_next_starts(stack, run, tmp_path, request_, answer, sentence):
    stack.companies["NKE"] = None
    stack.answers[request_] = [answer]

    assert run("--company", "NKE", "--company", "COST") == 0

    companies = result(tmp_path)["companies"]
    assert companies["NKE"] == {
        "peers": ["LULU", "DECK"], "run_id": None, "status": "failed", "error": sentence,
        "duration_seconds": None, "usage": [], "estimated_usd": None, "sections": {},
        "review_findings_by_rule": {}, "stored_findings_by_rule": {}, "judgments": {}}
    assert companies["COST"]["status"] == "completed"


@pytest.mark.parametrize("request_", ["GET /api/runs/1", "GET /api/companies/NKE/research"])
def test_a_refusal_after_the_run_started_keeps_its_id(stack, run, tmp_path, request_):
    stack.answers[request_] = [(404, {"error": "gone"})]

    assert run("--company", "NKE") == 0

    company = result(tmp_path)["companies"]["NKE"]
    assert (company["run_id"], company["status"], company["error"]) == (1, "failed", "gone")


def test_a_load_that_does_not_end_is_recorded_as_failed(stack, run, tmp_path):
    stack.companies["NKE"] = None
    stack.answers["GET /api/jobs/9"] = [(200, {"id": 9, "status": "running", "progress": None, "error": None})] * 1000

    run("--company", "NKE")

    assert result(tmp_path)["companies"]["NKE"]["error"] == "the load of NKE did not end in 30 minutes"


def test_the_file_is_written_after_every_company(stack, run, tmp_path):
    seen = []
    send = stack.send

    def watched(method, url, body=None):
        if body is not None:
            seen.append([list(json.loads(file.read_text())["companies"]) for file in tmp_path.glob("*.json")])
        return send(method, url, body)

    stack.send = watched

    run()

    assert seen == [[], [["NKE"]], [["NKE", "COST"]]]


def test_a_read_that_fails_is_tried_again(stack, run, tmp_path):
    stack.answers["GET /api/runs/1"] = [NoAnswer("reset")] * 10 + [(502, {"error": "bad gateway"})] * 9

    assert run("--company", "NKE") == 0

    assert result(tmp_path)["companies"]["NKE"]["status"] == "completed"


def test_twenty_failed_reads_stop_the_command_and_keep_what_it_wrote(stack, run, tmp_path, capsys):
    stack.answers["GET /api/runs/2"] = [NoAnswer("reset")] * 20

    assert run() == 1

    assert f"{BASE_URL} did not answer 20 times in a row" in capsys.readouterr().err
    assert list(result(tmp_path)["companies"]) == ["NKE"]
    assert len(stack.bodies) == 2


@pytest.mark.parametrize("failure", [NoAnswer("reset"), (503, {"error": "busy"})])
def test_a_post_is_never_sent_twice(stack, run, failure):
    stack.answers["POST /api/runs"] = [failure]

    run("--company", "NKE")

    assert stack.requests.count("POST /api/runs") == 1


def test_a_post_with_no_answer_stops_the_command(stack, run, capsys):
    stack.answers["POST /api/runs"] = [NoAnswer("reset")]

    assert run() == 1

    assert "may have started" in capsys.readouterr().err
    assert stack.requests.count("POST /api/runs") == 1


def test_research_is_read_until_nothing_more_follows(stack):
    pages = [(200, {"items": [1], "more": 1}), (200, {"items": [2], "more": 0})]
    urls = []

    def send(method, url, body=None):
        urls.append(url)
        return pages.pop(0)

    assert Client(BASE_URL, send, stack.sleep).research("NKE") == [1, 2]
    assert urls[1] == f"{BASE_URL}/api/companies/NKE/research?include_text=true&limit=100&offset=1"

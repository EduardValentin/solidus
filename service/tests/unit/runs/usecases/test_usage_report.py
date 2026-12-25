from datetime import UTC, datetime

from solidus.runs.ports.facade import ModelUsage, UsageRow
from solidus.runs.usecases.usage_report import usage_report

QUEUED = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
STARTED = datetime(2026, 12, 5, 12, 5, tzinfo=UTC)
ENDED = datetime(2026, 12, 5, 12, 10, tzinfo=UTC)
SMALL = ModelUsage("small-model", 10, 20, 30, 40)
LARGE = ModelUsage("large-model", 1, 2, 3, 4)


def row(run_id, company="ACME", kind="single_agent", agent="data-collector", status="completed", usage=(SMALL,),
        usd=0.004, started=STARTED):
    return UsageRow(run_id, kind, agent, company, status, tuple(usage), usd, QUEUED, started, ENDED)


def report(rows, limit=50, offset=0):
    return usage_report(rows, limit, offset, "a note")


def tokens(total):
    return {each["model"]: (each["input_tokens"], each["output_tokens"], each["cache_read_tokens"],
                            each["cache_write_tokens"]) for each in total["usage"]}


def test_each_total_equals_the_sum_of_its_runs():
    rows = [row(3, "BETA", agent="assistant", usd=1.0), row(2, usage=(SMALL, LARGE)), row(1)]

    totals = report(rows)["totals"]

    assert (totals["all"]["runs"], totals["all"]["estimated_usd"]) == (3, 1.01)
    assert tokens(totals["all"]) == {"small-model": (30, 60, 90, 120), "large-model": (1, 2, 3, 4)}
    assert [(each["company"], each["runs"], each["estimated_usd"]) for each in totals["by_company"]] == [
        ("BETA", 1, 1.0), ("ACME", 2, 0.01)]
    assert tokens(totals["by_company"][1]) == {"small-model": (20, 40, 60, 80), "large-model": (1, 2, 3, 4)}


def test_totals_of_equal_price_are_ordered_by_name():
    rows = [row(1, "BETA", usd=0.101), row(2, "ACME", usd=0.099)]

    assert [each["company"] for each in report(rows)["totals"]["by_company"]] == ["ACME", "BETA"]


def test_totals_cover_runs_beyond_the_page():
    rows = [row(number, usd=0.5) for number in (3, 2, 1)]

    page = report(rows, limit=1, offset=1)

    assert [run["run_id"] for run in page["runs"]] == [2]
    assert (page["totals"]["all"]["runs"], page["totals"]["all"]["estimated_usd"]) == (3, 1.5)


def test_a_one_agent_run_is_totalled_under_its_agent():
    rows = [row(4, agent="assistant"), row(3), row(2, kind="close_gaps", agent=None), row(1, agent=None)]

    page = report(rows)

    works = ["single_agent/assistant", "single_agent/data-collector", "close_gaps", "single_agent"]
    assert [run["work"] for run in page["runs"]] == works
    assert sorted(each["work"] for each in page["totals"]["by_kind"]) == sorted(works)
    assert report([row(1, kind="close_gaps")])["runs"][0]["work"] == "close_gaps"


def test_tokens_are_summed_per_model_and_kind_of_token():
    page = report([row(2, usage=(LARGE, SMALL)), row(1, usage=(LARGE,))])

    assert page["totals"]["all"]["usage"] == [
        {"model": "large-model", "input_tokens": 2, "output_tokens": 4, "cache_read_tokens": 6,
         "cache_write_tokens": 8},
        {"model": "small-model", "input_tokens": 10, "output_tokens": 20, "cache_read_tokens": 30,
         "cache_write_tokens": 40},
    ]


def test_a_failed_run_counts_with_what_it_used():
    page = report([row(3, status="failed"), row(2, status="cancelled"), row(1, status="budget_reached")])

    assert [(run["status"], run["status_label"]) for run in page["runs"]] == [
        ("failed", "failed"), ("cancelled", "cancelled"), ("budget_reached", "budget reached")]
    assert tokens(page["totals"]["all"]) == {"small-model": (30, 60, 90, 120)}
    assert page["totals"]["all"]["estimated_usd"] == 0.01


def test_a_run_that_used_nothing_is_listed_with_zero():
    page = report([row(1, status="queued", usage=(), usd=0.0, started=None)])

    [run] = page["runs"]
    assert (run["usage"], run["estimated_usd"], run["ran_at"]) == ([], 0.0, QUEUED.isoformat())
    assert page["totals"]["all"] == {"runs": 1, "usage": [], "estimated_usd": 0.0}


def test_a_run_is_listed_with_when_it_ran_and_its_rounded_price():
    [run] = report([row(7, usd=1.2345)])["runs"]

    assert run == {
        "run_id": 7, "kind": "single_agent", "work": "single_agent/data-collector", "company": "ACME",
        "ran_at": STARTED.isoformat(), "finished_at": ENDED.isoformat(), "status": "completed",
        "status_label": "done", "estimated_usd": 1.23,
        "usage": [{"model": "small-model", "input_tokens": 10, "output_tokens": 20, "cache_read_tokens": 30,
                   "cache_write_tokens": 40}],
    }


def test_the_page_is_bounded_and_says_more():
    rows = [row(number) for number in (3, 2, 1)]

    assert (len(report(rows, limit=2)["runs"]), report(rows, limit=2)["more"]) == (2, True)
    assert (len(report(rows, limit=2, offset=2)["runs"]), report(rows, limit=2, offset=2)["more"]) == (1, False)
    assert report([]) == {"runs": [], "more": False, "estimate_note": "a note", "totals": {
        "all": {"runs": 0, "usage": [], "estimated_usd": 0.0}, "by_company": [], "by_kind": []}}

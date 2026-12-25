import pytest

from solidus.threads.ports.facade import ThreadRefused


def questions(answer: dict) -> list[str]:
    return [group["question"] for group in answer["groups"]]


def test_groups_are_ordered_by_latest_activity(world):
    revenue = world.ask("Revenue?")
    world.ask("Debt?")
    failed = world.ask("Cash?", None, status="failed")
    world.ask("Margins?")
    world.ask("And before?", follow_up_to=revenue)
    world.end(world.service.retry_message(company="NKE", message_id=failed))

    answer = world.service.thread(company="NKE")

    assert questions(answer) == ["Cash?", "Revenue?", "Margins?", "Debt?"]
    group = answer["groups"][1]
    assert (group["follow_ups"], group["last_activity"]) == (1, group["messages"][1]["sent_at"])


def test_a_group_takes_the_state_of_its_newest_message(world):
    question = world.ask("Revenue?")
    world.ask("And before?", "It was", question, status="budget_reached")

    [group] = world.service.thread(company="NKE")["groups"]

    assert group["state"] == "budget_reached"
    assert [message["reply"]["state"] for message in group["messages"]] == ["done", "budget_reached"]


def test_a_group_can_be_followed_up_once_it_has_an_answer(world):
    world.ask("Never answered?", None, status="failed")
    world.ask("Cut before a word?", " ", status="budget_reached")
    world.ask("Cut late?", "It was", status="budget_reached")
    answered = world.ask("Answered?")
    world.ask("Then failed?", None, answered, status="failed")

    groups = world.service.thread(company="NKE")["groups"]

    assert {group["question"]: group["can_follow_up"] for group in groups} == {
        "Never answered?": False, "Cut before a word?": False, "Cut late?": True, "Answered?": True}


@pytest.mark.parametrize("search", ["inventory", "INVENTORY  build", " inventory\nbuild "])
def test_the_filter_reads_questions_and_replies(world, search):
    asked = world.ask("What of the inventory   build-up?")
    world.ask("And cash?", follow_up_to=asked)
    world.ask("What went wrong?", "The Inventory build in China.")
    world.ask("Debt?")

    answer = world.service.thread(company="NKE", search=search)

    assert questions(answer) == ["What went wrong?", "What of the inventory   build-up?"]
    assert len(answer["groups"][1]["messages"]) == 2
    assert answer["more"] == 0


def test_a_blank_filter_keeps_every_group(world):
    world.ask("Revenue?")
    assert questions(world.service.thread(company="NKE", search="  ")) == ["Revenue?"]


def test_the_history_is_bounded_and_says_how_many_more(world):
    for number in range(5):
        world.ask(f"Question {number}?")

    first = world.service.thread(company="NKE", limit=2)
    last = world.service.thread(company="NKE", limit=2, offset=4)

    assert (questions(first), first["more"]) == (["Question 4?", "Question 3?"], 3)
    assert (questions(last), last["more"]) == (["Question 0?"], 0)
    assert world.service.thread(company="NKE", offset=9) == {
        "company": "NKE", "working": None, "groups": [], "more": 0}


def test_without_a_filter_only_the_runs_of_the_shown_groups_are_read(world):
    for number in range(5):
        world.ask(f"Question {number}?")
    world.runs_read.clear()

    world.service.thread(company="NKE", limit=2, offset=2)

    newest, shown = 5, {3, 2}
    assert world.runs_read == {run_id: 1 for run_id in {newest, *shown}}


def test_a_wrong_page_is_refused_with_every_reason(world):
    with pytest.raises(ThreadRefused) as refused:
        world.service.thread(company="ACME", limit=51, offset=-1)

    assert refused.value.reasons == (
        "limit must be between 1 and 50", "offset must be 0 or more",
        "ACME is not loaded; load it with request_load first")

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from solidus.threads.ports.facade import ThreadRefused
from solidus.threads.usecases.facade import ThreadService


def refusals(call, **arguments) -> tuple[str, ...]:
    with pytest.raises(ThreadRefused) as refused:
        call(**{"company": "NKE", **arguments})
    return refused.value.reasons


def messages(world, company: str = "NKE") -> list[dict]:
    return [message for group in world.service.thread(company=company)["groups"] for message in group["messages"]]


def test_a_message_is_stored_with_the_run_it_started(world):
    sent = world.send("  What was revenue?\n", company="nke")

    [stored] = world.store.messages("NKE")
    assert (stored.text, stored.question_id, stored.run_id) == ("What was revenue?", None, sent["run_id"])
    assert sent == {
        "message": {
            "id": stored.id, "text": "What was revenue?", "sent_at": stored.sent_at.isoformat(),
            "reply": {"run_id": stored.run_id, "state": "waiting", "text": None, "error": None, "started_runs": []},
        },
        "question_id": stored.id,
        "run_id": stored.run_id,
    }
    assert world.input_of(sent) == "Company: NKE\nThe owner now writes:\nWhat was revenue?"


def test_a_follow_up_to_a_follow_up_joins_the_original_question(world):
    question = world.ask("Revenue?")
    follow_up = world.ask("Before?", follow_up_to=question)

    sent = world.send("And why?", follow_up)

    assert sent["question_id"] == question
    assert [message.question_id for message in world.store.messages("NKE")] == [None, question, question]
    assert "Owner, " in world.input_of(sent) and world.input_of(sent).count("You: An answer.") == 2


def test_a_follow_up_to_an_old_question_is_accepted(world):
    old = world.ask("Revenue?", "It was $46.4 billion.")
    for number in range(60):
        world.ask(f"Question {number}?")

    sent = world.send("And before?", old)

    assert sent["question_id"] == old
    assert "It was $46.4 billion." in world.input_of(sent)
    assert "Question 5" not in world.input_of(sent)


def test_a_follow_up_without_an_answer_is_refused(world):
    question = world.ask("Revenue?", None, status="failed")

    assert refusals(world.service.send_message, text="And before?", follow_up_to=question) == (
        f"question {question} has no answer to follow up on; send it again with retry_message",)


def test_a_follow_up_to_the_question_being_answered_is_refused_for_the_reply_alone(world):
    sent = world.send("Revenue?")

    assert refusals(world.service.send_message, text="And before?", follow_up_to=sent["message"]["id"]) == (
        f"a reply is still being written for NKE; read it with thread, or cancel run {sent['run_id']}",)


def test_a_refused_message_lists_every_reason(world):
    unanswered = world.ask("Revenue?", None, status="cancelled")
    working = world.send("Debt?")
    busy = f"a reply is still being written for NKE; read it with thread, or cancel run {working['run_id']}"

    assert refusals(world.service.send_message, text=" \n", follow_up_to=99) == (
        "text is required; write the question or the request",
        "NKE has no message 99; list the questions with thread", busy)
    assert refusals(world.service.send_message, text="x" * 4001, follow_up_to=unanswered) == (
        "text has 4001 characters; a message holds at most 4000",
        f"question {unanswered} has no answer to follow up on; send it again with retry_message", busy)
    assert refusals(world.service.send_message, company="ACME", text="") == (
        "text is required; write the question or the request",
        "ACME is not loaded; load it with request_load first")
    assert refusals(world.service.send_message, company="not a ticker", text="") == (
        "text is required; write the question or the request", "not a ticker is not a valid ticker symbol")
    assert len(world.store.messages("NKE")) == 2


def test_the_longest_message_is_accepted_after_its_spaces_are_cut(world):
    assert len(world.send(f" {'x' * 4000} ")["message"]["text"]) == 4000


def test_a_message_of_another_company_is_unknown(world):
    other = world.ask("Revenue?", company="LULU")

    unknown = (f"NKE has no message {other}; list the questions with thread",)
    assert refusals(world.service.send_message, text="And before?", follow_up_to=other) == unknown
    assert refusals(world.service.retry_message, message_id=other) == unknown


def test_a_message_is_refused_while_a_reply_is_written(world):
    failed = world.ask("Debt?", None, status="failed")
    working = world.send("Revenue?")
    busy = (f"a reply is still being written for NKE; read it with thread, or cancel run {working['run_id']}",)

    assert refusals(world.service.send_message, text="Cash?") == busy
    world.runs.start(working["run_id"])
    assert refusals(world.service.send_message, text="Cash?") == busy
    assert refusals(world.service.retry_message, message_id=failed) == busy
    assert refusals(world.service.retry_message, message_id=working["message"]["id"]) == busy

    assert world.send("Cash?", company="LULU")["run_id"]
    world.end(working)
    assert world.send("Cash?")["run_id"]


def test_a_message_is_refused_while_an_older_one_sent_again_is_answered(world):
    failed = world.ask("Debt?", None, status="failed")
    world.ask("Revenue?")
    again = world.service.retry_message(company="NKE", message_id=failed)

    assert refusals(world.service.send_message, text="Cash?") == (
        f"a reply is still being written for NKE; read it with thread, or cancel run {again['run_id']}",)


def test_of_two_messages_sent_at_once_one_is_refused(world):
    def slow_start(company: str, text: str, scope: str, resume) -> dict:
        time.sleep(0.05)
        return world.start_reply(company, text, scope, resume)

    service = ThreadService(replace(world.ports, start_reply=slow_start))

    def send(text: str) -> bool:
        try:
            service.send_message(company="NKE", text=text)
        except ThreadRefused:
            return False
        return True

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(send, ["Revenue?", "Debt?"])) == [False, True]
    assert len(world.store.messages("NKE")) == 1
    assert len(world.runs.list("NKE", None, False, 10, 0)[0]) == 1


@pytest.mark.parametrize("status", ["failed", "cancelled", "budget_reached"])
def test_a_message_sent_again_keeps_its_place(world, status):
    question = world.ask("Revenue?")
    failed = world.ask("Before?", "It was", question, status=status)
    world.ask("And why?", follow_up_to=question)
    first_sent = world.store.messages("NKE")[1]

    again = world.service.retry_message(company="nke", message_id=failed)

    assert (again["message"]["id"], again["question_id"], again["message"]["text"]) == (failed, question, "Before?")
    assert again["run_id"] != first_sent.run_id
    assert [message["text"] for message in messages(world)] == ["Revenue?", "Before?", "And why?"]
    assert world.store.messages("NKE")[1].sent_at > first_sent.sent_at
    assert "Owner, " in world.input_of(again) and "And why?" not in world.input_of(again)
    assert world.input_of(again).endswith("The owner now writes:\nBefore?")


def test_an_original_question_sent_again_has_no_earlier_part(world):
    failed = world.ask("Revenue?", None, status="failed")

    again = world.service.retry_message(company="NKE", message_id=failed)

    assert world.input_of(again) == "Company: NKE\nThe owner now writes:\nRevenue?"


def test_a_message_with_its_reply_is_not_sent_again(world):
    answered = world.ask("Revenue?")

    assert refusals(world.service.retry_message, message_id=answered) == (
        f"message {answered} already has its reply; ask a follow-up with send_message",)


def test_a_refused_retry_lists_every_reason(world):
    answered = world.ask("Revenue?")
    working = world.send("Debt?")

    assert refusals(world.service.retry_message, message_id=answered) == (
        f"message {answered} already has its reply; ask a follow-up with send_message",
        f"a reply is still being written for NKE; read it with thread, or cancel run {working['run_id']}")
    assert refusals(world.service.retry_message, company="ACME", message_id=7) == (
        "ACME has no message 7; list the questions with thread",
        "ACME is not loaded; load it with request_load first")


def test_a_reply_takes_its_state_and_text_from_its_run(world):
    sent = world.send("Revenue?")

    def reply() -> tuple:
        [message] = messages(world)
        return tuple(message["reply"][key] for key in ("run_id", "state", "text", "error"))

    assert reply() == (sent["run_id"], "waiting", None, None)
    world.runs.start(sent["run_id"])
    assert reply() == (sent["run_id"], "working", None, None)
    world.end(sent, "It was", "budget_reached", "the budget ended")
    assert reply() == (sent["run_id"], "budget_reached", "It was", "the budget ended")

    for status, state in (("completed", "done"), ("failed", "failed"), ("cancelled", "cancelled")):
        world.ask("Next?", status=status)
        assert world.service.thread(company="NKE")["groups"][0]["state"] == state


def test_a_reply_names_the_runs_it_started(world):
    sent = world.send("Judge the inventory.")
    started = world.runs.create("judgment", "NKE", {}, 2.0, sent["run_id"])
    world.end(sent)

    [message] = messages(world)

    assert message["reply"]["started_runs"] == [
        {"run_id": started.id, "kind": "judgment", "status_label": "waiting"}]


def test_the_working_reply_is_named_whatever_the_filter(world):
    question = world.ask("Revenue?")
    world.ask("Debt?")
    sent = world.send("And before?", question)
    working = {"question_id": question, "message_id": sent["message"]["id"], "run_id": sent["run_id"]}

    assert world.service.thread(company="NKE", search="no such text") == {
        "company": "NKE", "working": working, "groups": [], "more": 0}
    assert world.service.thread(company="NKE", limit=1, offset=1)["working"] == working
    world.end(sent)
    assert world.service.thread(company="NKE")["working"] is None


def test_an_older_reply_that_is_continued_is_the_working_one(world):
    first = world.send("What was revenue?")
    world.end(first, None, "failed", "broke")
    world.ask("What was the margin?")
    world.run_service.continue_run(run_id=first["run_id"], budget_usd=None)

    assert world.service.thread(company="NKE")["working"] == {
        "question_id": 1, "message_id": 1, "run_id": first["run_id"]}
    with pytest.raises(ThreadRefused, match="a reply is still being written for NKE"):
        world.send("And the debt?")


def test_notebook_is_personal_and_keeps_the_canonical_answer(world):
    question = world.ask("What happened?", "Original")
    change = {"action": "Simplify", "copies": [
        {"key": f"answer:company:{question}:{question}", "original": "Original", "text": "Personal"}]}
    saved = world.service.save_edit(company="nke", revision=0, change=change)
    assert saved == {"revision": 1}
    assert world.service.notebook(company="NKE") == {"edits": [change]}
    assert world.service.notebook(company="LULU") == {"edits": []}
    assert messages(world)[0]["reply"]["text"] == "Original"


def test_an_outdated_notebook_cannot_overwrite_a_newer_edit(world):
    world.service.save_edit(company="NKE", revision=0, change={"action": "Pin"})
    assert refusals(world.service.save_edit, revision=0, change={"action": "Undo"})
    assert world.service.notebook(company="NKE") == {"edits": [{"action": "Pin"}]}


def test_search_finds_the_current_personal_title_and_preserves_the_original_question(world):
    question = world.ask("What happened?", "Original")
    for revision, name in enumerate(("Old title", "Margin trend")):
        change = {"copies": [{"key": f"title:{question}", "text": name}]}
        world.service.save_edit(company="NKE", revision=revision, change=change)
    found = world.service.thread(company="NKE", search="margin TREND")
    assert found["groups"][0]["question"] == "What happened?"
    assert not world.service.thread(company="NKE", search="old title")["groups"]


def test_a_fold_cannot_replace_an_answer_that_changed_while_previewing(world):
    question = world.ask("What happened?", "Newer answer")
    change = {"action": "Fold into", "copies": [
        {"key": f"answer:company:{question}:{question}", "original": "Older answer", "text": "Merged"}]}
    assert refusals(world.service.save_edit, revision=0, change=change)
    assert world.service.notebook(company="NKE") == {"edits": []}

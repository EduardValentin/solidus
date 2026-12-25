from datetime import UTC, datetime, timedelta

from solidus.threads.ports.facade import Message
from solidus.threads.usecases.facade import company_header
from solidus.threads.usecases.reply_input import Exchange, reply_input

ASKED = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
HEADER = "Company: NKE (NIKE, Inc.). Depth: loaded. Data collected: 2026-12-01.\nResearch items: none"
NKE = {"ticker": "NKE", "name": "NIKE, Inc.", "depth": "loaded", "loaded_at": "2026-11-20T08:00:00+00:00",
       "refreshed_at": "2026-12-01T08:00:00+00:00"}


def item(name: str, state: str = "passed", needs_renewal: bool = False) -> dict:
    return {"item": name, "state": state, "needs_renewal": needs_renewal, "text": "The stored prose."}


def exchange(number: int, text: str, reply: str | None, status: str = "completed", label: str = "done") -> Exchange:
    message = Message(number, "NKE", text, None if number == 1 else 1, number, ASKED + timedelta(days=number - 1))
    return Exchange(message, {"id": number, "status": status, "status_label": label, "result": reply})


def test_the_header_lists_the_items_without_text():
    items = [item("section:business"), item("judgment:line:line_item:inventory", "has_findings", True),
             item("section:risks", "missing")]

    assert company_header(NKE, items) == (
        "Company: NKE (NIKE, Inc.). Depth: loaded. Data collected: 2026-12-01.\n"
        "Research items:\n"
        "section:business passed\n"
        "judgment:line:line_item:inventory has_findings, needs renewal"
    )


def test_a_header_with_nothing_saved_says_none():
    assert company_header(NKE, [item("section:risks", "missing")]) == HEADER


def test_a_company_never_refreshed_was_collected_on_the_day_it_was_loaded():
    assert "Data collected: 2026-11-20." in company_header({**NKE, "refreshed_at": None}, [])


def test_the_header_lists_at_most_fifty_items():
    lines = company_header(NKE, [item(f"section:{number}") for number in range(60)]).splitlines()
    assert (len(lines), lines[-1]) == (52, "section:49 passed")


def test_a_new_question_has_no_earlier_part():
    assert reply_input(HEADER, [], "What was revenue?") == f"{HEADER}\nThe owner now writes:\nWhat was revenue?"


def test_a_follow_up_gets_its_whole_group_in_order():
    earlier = [exchange(1, "What was revenue?", "It was $46.4 billion."),
               exchange(2, "Before?", "It was $51.4 billion.")]

    assert reply_input(HEADER, earlier, "And why?") == (
        f"{HEADER}\n"
        "This question so far:\n"
        "Owner, 2026-12-01: What was revenue?\n"
        "You: It was $46.4 billion.\n"
        "Owner, 2026-12-02: Before?\n"
        "You: It was $51.4 billion.\n"
        "The owner now writes:\n"
        "And why?"
    )


def test_an_unanswered_message_says_so():
    earlier = [exchange(1, "What was revenue?", None, "failed", "failed"),
               exchange(2, "Margins?", "It was 4", "cancelled", "cancelled"),
               exchange(3, "Debt?", "", "budget_reached", "budget reached"),
               exchange(4, "Cash?", "Cash was", "budget_reached", "budget reached")]

    replies = [line for line in reply_input(HEADER, earlier, "Again?").splitlines() if line.startswith("You: ")]
    assert replies == ["You: no answer: failed", "You: no answer: cancelled", "You: no answer: budget reached",
                       "You: Cash was"]


def test_a_long_group_cuts_the_middle_and_leaves_no_message_out():
    earlier = [exchange(number, str(number) * 1000, "abcdefgh"[number - 1] * 5000) for number in range(1, 7)]

    lines = reply_input(HEADER, earlier, "And now?").splitlines()

    questions = [line.partition(": ")[2] for line in lines if line.startswith("Owner, ")]
    replies = [line.removeprefix("You: ") for line in lines if line.startswith("You: ")]
    assert questions == ["1" * 1000, "2" * 300 + "…", "3" * 300 + "…", "4" * 1000, "5" * 1000, "6" * 1000]
    assert replies == ["a" * 5000, "b" * 300 + "…", "c" * 300 + "…", "d" * 5000, "e" * 5000, "f" * 5000]


def test_a_group_of_exactly_the_limit_is_given_in_full():
    earlier = [exchange(number, "q" * 1000, "r" * 7000) for number in range(1, 4)]
    assert "…" not in reply_input(HEADER, earlier, "And now?")

    earlier[1] = exchange(2, "q" * 1000, "r" * 7001)
    assert reply_input(HEADER, earlier, "And now?").count("…") == 2


def test_an_older_exchange_is_not_kept_in_full_beyond_one_that_is_cut():
    earlier = [exchange(1, "one", "a"), exchange(2, "2" * 400, "b"), exchange(3, "three", "c" * 24000),
               exchange(4, "four", "d")]

    text = reply_input(HEADER, earlier, "And now?")

    assert "2" * 301 not in text
    assert "c" * 301 not in text
    assert "You: d" in text


def test_the_original_and_the_newest_exchange_stay_whole_over_the_limit():
    earlier = [exchange(1, "one", "a" * 20000), exchange(2, "2" * 400, "b"), exchange(3, "three", "c" * 20000)]

    text = reply_input(HEADER, earlier, "And now?")

    assert "a" * 20000 in text
    assert "c" * 20000 in text
    assert "2" * 300 + "…" in text


def test_other_questions_are_left_out(world):
    first = world.ask("What was revenue?", "It was $46.4 billion.")
    world.ask("Who runs the company?", "Elliott Hill.")

    given = world.input_of(world.send("And the year before?", follow_up_to=first))

    assert "What was revenue?" in given and "It was $46.4 billion." in given
    assert "Who runs the company?" not in given and "Elliott Hill." not in given

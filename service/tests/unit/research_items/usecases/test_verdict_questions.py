import pytest

from solidus.research_items.usecases.verdict_questions import JUDGMENT_LINE, question_refusals, VERDICT_QUESTIONS

ASKED = [f"**{question}** Yes." for question in VERDICT_QUESTIONS]
JUDGED = f"{JUDGMENT_LINE} it passes."
NO_FIRST_JUDGMENT = "the body lacks the line **Judgment:** after the fifth question"
NO_SECOND_JUDGMENT = "the body lacks the line **Judgment:** after the tenth question"


def body(*paragraphs):
    return "\n\n".join(paragraphs)


def lacks(number):
    return f'the body lacks the question "{VERDICT_QUESTIONS[number - 1]}"; open a paragraph with it in bold'


def out_of_order(earlier, later):
    return (f'the questions are out of order; "{VERDICT_QUESTIONS[earlier - 1]}" '
            f'must come before "{VERDICT_QUESTIONS[later - 1]}"')


def test_ten_questions_and_two_judgments_in_order_are_accepted():
    assert question_refusals(body(*ASKED[:5], JUDGED, *ASKED[5:], JUDGED)) == []


def test_a_question_may_wrap_and_have_further_paragraphs_and_windows_line_ends():
    wrapped = ASKED[0].replace(" ", "\n", 3)
    text = body(wrapped, "Revenue grew.", *ASKED[1:5], "The moat is wide.", JUDGED, *ASKED[5:], "Yes.", JUDGED)
    assert question_refusals(text) == []
    assert question_refusals(text.replace("\n", "\r\n")) == []


@pytest.mark.parametrize("written", [
    VERDICT_QUESTIONS[1],
    f"First: **{VERDICT_QUESTIONS[1]}** Yes.",
    f"**{VERDICT_QUESTIONS[1][:-1]}** Yes.",
])
def test_a_question_that_does_not_open_a_paragraph_in_bold_is_missing_and_not_out_of_order(written):
    text = body(ASKED[0], written, *ASKED[2:5], JUDGED, *ASKED[5:], JUDGED)
    assert question_refusals(text) == [lacks(2)]


def test_a_question_on_the_line_after_another_opens_no_paragraph():
    text = body(f"{ASKED[0]}\n{ASKED[1]}", *ASKED[2:5], JUDGED, *ASKED[5:], JUDGED)
    assert question_refusals(text) == [lacks(2)]


def test_questions_out_of_order_are_named():
    text = body(ASKED[1], ASKED[0], *ASKED[2:5], JUDGED, *ASKED[5:], JUDGED)
    assert question_refusals(text) == [out_of_order(1, 2)]


def test_order_is_judged_across_a_missing_question():
    text = body(ASKED[2], ASKED[0], *ASKED[3:5], JUDGED, *ASKED[5:], JUDGED)
    assert question_refusals(text) == [lacks(2), out_of_order(1, 3)]


@pytest.mark.parametrize(("paragraphs", "reasons"), [
    ((*ASKED[:5], *ASKED[5:], JUDGED), [NO_FIRST_JUDGMENT]),
    ((*ASKED[:5], JUDGED, *ASKED[5:]), [NO_SECOND_JUDGMENT]),
    ((*ASKED[:4], JUDGED, ASKED[4], *ASKED[5:], JUDGED), [NO_FIRST_JUDGMENT]),
    ((*ASKED[:6], JUDGED, *ASKED[6:], JUDGED), [NO_FIRST_JUDGMENT]),
    ((*ASKED[:5], JUDGED, *ASKED[5:9], JUDGED, ASKED[9]), [NO_SECOND_JUDGMENT]),
    ((*ASKED[:5], f"So. {JUDGED}", *ASKED[5:], JUDGED), [NO_FIRST_JUDGMENT]),
    (ASKED, [NO_FIRST_JUDGMENT, NO_SECOND_JUDGMENT]),
])
def test_a_judgment_out_of_its_place_is_missing(paragraphs, reasons):
    assert question_refusals(body(*paragraphs)) == reasons


@pytest.mark.parametrize("absent", [5, 6, 10])
def test_the_place_of_a_judgment_follows_the_questions_present(absent):
    paragraphs = [*ASKED[:5], JUDGED, *ASKED[5:], JUDGED]
    paragraphs.remove(ASKED[absent - 1])
    assert question_refusals(body(*paragraphs)) == [lacks(absent)]


def test_one_judgment_does_not_count_for_both_when_the_last_five_questions_are_missing():
    missing = [lacks(number) for number in range(6, 11)]
    assert question_refusals(body(*ASKED[:5], JUDGED)) == [*missing, NO_SECOND_JUDGMENT]
    assert question_refusals(body(*ASKED[:5], JUDGED, JUDGED)) == missing

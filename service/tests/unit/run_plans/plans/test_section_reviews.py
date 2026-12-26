import pytest

from solidus.run_plans.plans.facade import (
    end_step,
    review_state,
    review_steps,
    section_review,
    settled,
    Subject,
)
from solidus.run_plans.ports.facade import StepResult
from solidus.runs.ports.facade import AgentResult

SUBJECT = Subject("management", "management-analyst", ("management", "capital_allocation"))
CLEAN = StepResult("", (), None)
WRITTEN = {"write.management": CLEAN}


def reviewed(number: int, *facts: str, prose: tuple[str, ...] = ()) -> dict[str, StepResult]:
    return {f"review.management.{number}.prose-reviewer": StepResult("", prose, None),
            f"review.management.{number}.fact-checker": StepResult("", facts, None)}


FACT = "management: 1: source: c"
PASSED = WRITTEN | reviewed(0)
REPORTED = (WRITTEN | reviewed(0, "management: 1: source: a") | {"fix.management.1": CLEAN}
            | reviewed(1, "management: 1: source: b") | {"fix.management.2": CLEAN}
            | {"review.management.2.fact-checker": StepResult("", (FACT,), None)})
WITHHELD = REPORTED | {"withhold.management": StepResult("management", (), None)}
CUT = WITHHELD | {"cut.management": CLEAN}


def never(*_) -> str:
    raise AssertionError("no step is run")


def ending(done) -> str | None:
    step = end_step("ACME", SUBJECT, done, never, never)
    return None if step is None else step.key


def test_a_subject_is_written_then_reviewed_by_both():
    review = section_review("ACME", SUBJECT)

    [write] = review_steps(review, {})
    reviews = review_steps(review, WRITTEN)

    assert (write.key, write.agent) == ("write.management", "management-analyst")
    assert write.input == "Company: ACME\nTask: write\nSections: management, capital_allocation"
    assert [(step.key, step.agent) for step in reviews] == [
        ("review.management.0.prose-reviewer", "prose-reviewer"),
        ("review.management.0.fact-checker", "fact-checker")]
    assert {step.input for step in reviews} == {"Company: ACME\nTask: review\nSections: management, capital_allocation"}


def test_the_writer_is_told_the_panels_of_the_page():
    review = section_review("ACME", SUBJECT, [(3, "Revenue"), (7, "Debt")])

    assert review.write_input.splitlines()[-1] == "Panels: 3 Revenue; 7 Debt"
    assert "Panels:" not in review.review_input


def test_findings_left_are_withheld_then_cut_then_closed():
    assert [ending(done) for done in (REPORTED, WITHHELD, CUT, CUT | {"close.management": CLEAN})] == [
        "withhold.management", "cut.management", "close.management", None]


def test_the_withhold_step_is_given_the_findings_of_the_service_and_the_fact_checker():
    asked = []

    def withhold(company, keys, findings) -> str:
        asked.append((company, keys, findings))
        return "management"

    step = end_step("ACME", SUBJECT, REPORTED, withhold, never)

    assert step.action() == "management"
    assert asked == [("ACME", SUBJECT.keys, (f"fact-checker: {FACT}",))]


def test_the_writer_cuts_and_repairs_in_its_own_conversation():
    fixed = WITHHELD | {"fix.management.2": StepResult(
        "", (), AgentResult("", "completed", None, (), 0.0, "conversation-7"))}

    step = end_step("ACME", SUBJECT, fixed, never, never)

    assert (step.agent, step.conversation) == ("management-analyst", "conversation-7")
    assert step.input.splitlines()[:3] == ["Company: ACME", "Sections: management, capital_allocation", "Task: cut"]
    assert step.input.splitlines()[-1] == f"fact-checker: {FACT}"


@pytest.mark.parametrize("rule", [
    "Delete the statement that each finding below names",
    "says only that a true statement names no source, and gives the source that shows it, keep the statement and add",
    "repair only what depended on a deleted statement",
    "a count or total of listed items",
    "Add no new fact, figure or other source",
])
def test_the_cut_is_told_what_it_may_change(rule):
    assert rule in end_step("ACME", SUBJECT, WITHHELD, never, never).input


@pytest.mark.parametrize("facts, withheld", [
    ("management: 0: missing: it is not saved", "management"),
    (FACT, ""),
])
def test_nothing_is_cut_where_nothing_was_saved(facts, withheld):
    done = REPORTED | {"review.management.2.fact-checker": StepResult("", (facts,), None),
                       "withhold.management": StepResult(withheld, (), None)}

    assert ending(done) == "close.management"


@pytest.mark.parametrize("done", [{}, WRITTEN, PASSED, CUT | {"close.management": CLEAN}])
def test_a_subject_with_nothing_left_to_end_gets_no_step(done):
    assert ending(done) is None


def test_open_points_are_closed_onto_a_passed_subject():
    done = WRITTEN | reviewed(0, prose=("management: 1: clarity: d",)) | {"fix.management.1": CLEAN} | reviewed(
        1, prose=("management: 1: clarity: e",)) | {"fix.management.2": CLEAN} | {
        "review.management.2.fact-checker": CLEAN}
    asked = []

    step = end_step("ACME", SUBJECT, done, never, lambda *given: asked.append(given) or "")
    step.action()

    assert step.key == "close.management"
    assert asked == [("ACME", SUBJECT.keys, (), ("management: 1: clarity: e",))]


def test_a_subject_is_settled_when_passed_or_closed():
    assert review_state(section_review("ACME", SUBJECT), REPORTED) == "reported"
    assert [settled("ACME", SUBJECT, done) for done in (
        {}, WRITTEN, PASSED, REPORTED, WITHHELD, CUT, CUT | {"close.management": CLEAN})] == [
        False, False, True, False, False, False, True]

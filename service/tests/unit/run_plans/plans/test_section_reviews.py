import pytest

from solidus.run_plans.plans.facade import (
    review_state,
    review_steps,
    section_review,
    settled,
    Subject,
    withhold_step,
)
from solidus.run_plans.ports.facade import StepResult

SUBJECT = Subject("management", "management-analyst", ("management", "capital_allocation"))
CLEAN = StepResult("", (), None)
WRITTEN = {"write.management": CLEAN}


def reviewed(number: int, *facts: str) -> dict[str, StepResult]:
    return {f"review.management.{number}.prose-reviewer": CLEAN,
            f"review.management.{number}.fact-checker": StepResult("", facts, None)}


PASSED = WRITTEN | reviewed(0)
REPORTED = (WRITTEN | reviewed(0, "management: 1: source: a") | {"fix.management.1": CLEAN}
            | reviewed(1, "management: 1: source: b") | {"fix.management.2": CLEAN}
            | reviewed(2, "management: 1: source: c"))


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


def test_a_reported_subject_gets_a_withhold_step():
    asked = []

    def withhold(company, keys, findings) -> str:
        asked.append((company, keys, findings))
        return "management"

    step = withhold_step("ACME", SUBJECT, REPORTED, withhold)

    assert step.key == "withhold.management"
    assert step.action() == "management"
    assert asked == [("ACME", SUBJECT.keys, ("fact-checker: management: 1: source: c",))]


@pytest.mark.parametrize("done", [{}, WRITTEN, PASSED, REPORTED | {"withhold.management": CLEAN}])
def test_a_subject_with_nothing_to_withhold_gets_no_withhold_step(done):
    assert withhold_step("ACME", SUBJECT, done, lambda *_: "") is None


def test_a_subject_is_settled_when_passed_or_withheld():
    assert review_state(section_review("ACME", SUBJECT), REPORTED) == "reported"
    assert [settled("ACME", SUBJECT, done) for done in (
        {}, WRITTEN, PASSED, REPORTED, REPORTED | {"withhold.management": CLEAN})] == [
        False, False, True, False, True]

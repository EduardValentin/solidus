import pytest

from solidus.run_plans.plans.facade import open_findings, open_points, Review, review_state, review_steps
from solidus.run_plans.ports.facade import AgentStep, StepResult
from solidus.runs.ports.facade import AgentResult

REVIEW = Review("business", "business-analyst", "Write the report.", ("prose-reviewer", "fact-checker"),
                "Review the report.", after=("collect",))
CONVERSATION = "conversation-1"


def ended(*findings: str, conversation: str | None = None) -> StepResult:
    return StepResult("", findings, AgentResult("", "completed", None, (), 0.0, conversation))


def reviewed(number: int, prose: tuple[str, ...] = (), facts: tuple[str, ...] = ()) -> dict[str, StepResult]:
    return {f"review.business.{number}.prose-reviewer": ended(*prose),
            f"review.business.{number}.fact-checker": ended(*facts)}


WRITTEN = {"write.business": ended(conversation=CONVERSATION)}
FIRST_FINDINGS = reviewed(0, prose=("Too long.", "Too vague."), facts=("Revenue is wrong.",))
FIRST_FIX = {"fix.business.1": ended(conversation=CONVERSATION)}
SECOND_FIX = {"fix.business.2": ended(conversation=CONVERSATION)}


def keys(done) -> list[str]:
    return [step.key for step in review_steps(REVIEW, done)]


def test_the_writer_goes_first():
    assert review_steps(REVIEW, {}) == [
        AgentStep("write.business", "business-analyst", "Write the report.", after=("collect",))]
    assert review_state(REVIEW, {}) == "working"


def test_every_reviewer_of_a_round_works_together_and_must_report():
    assert review_steps(REVIEW, WRITTEN) == [
        AgentStep(f"review.business.0.{reviewer}", reviewer, "Review the report.", after=("write.business",),
                  must_report=True)
        for reviewer in ("prose-reviewer", "fact-checker")]


def test_a_round_ends_with_its_last_reviewer():
    done = WRITTEN | {"review.business.0.prose-reviewer": ended("Too long.")}

    assert keys(done) == ["review.business.0.fact-checker"]
    assert (review_state(REVIEW, done), open_findings(REVIEW, done)) == ("working", ())


@pytest.mark.parametrize("done", [
    WRITTEN | reviewed(0),
    WRITTEN | FIRST_FINDINGS | FIRST_FIX | reviewed(1),
    WRITTEN | FIRST_FINDINGS | FIRST_FIX | reviewed(1, facts=("Wrong.",)) | SECOND_FIX | reviewed(2),
])
def test_a_round_without_findings_passes(done):
    assert (review_steps(REVIEW, done), review_state(REVIEW, done), open_findings(REVIEW, done)) == ([], "passed", ())


def test_a_fix_is_given_the_findings_and_goes_on_with_the_writers_conversation():
    assert review_steps(REVIEW, WRITTEN | FIRST_FINDINGS) == [AgentStep(
        "fix.business.1", "business-analyst",
        "prose-reviewer: Too long.\nprose-reviewer: Too vague.\nfact-checker: Revenue is wrong.",
        after=("review.business.0.prose-reviewer", "review.business.0.fact-checker"), conversation=CONVERSATION)]


def test_a_fix_follows_findings_at_most_twice():
    done, followed = WRITTEN | FIRST_FINDINGS, []
    for more in (FIRST_FIX, reviewed(1, facts=("Still wrong.",)), SECOND_FIX, reviewed(2, facts=("Still wrong.",))):
        followed.append(keys(done))
        done = done | more

    assert followed == [["fix.business.1"], ["review.business.1.prose-reviewer", "review.business.1.fact-checker"],
                        ["fix.business.2"], ["review.business.2.fact-checker"]]
    assert keys(done) == []


def test_findings_left_after_the_second_fix_are_reported_without_the_prose_reviewers():
    done = (WRITTEN | FIRST_FINDINGS | FIRST_FIX | reviewed(1, prose=("Too long.",), facts=("Wrong.",)) | SECOND_FIX
            | {"review.business.2.fact-checker": ended("Still wrong.")})

    assert review_state(REVIEW, done) == "reported"
    assert open_findings(REVIEW, done) == ("fact-checker: Still wrong.",)
    assert open_points(REVIEW, done) == ("Too long.",)


def test_prose_points_alone_never_hold_the_text_back():
    done = (WRITTEN | reviewed(0, prose=("Too long.",)) | FIRST_FIX | reviewed(1, prose=("Still long.",))
            | SECOND_FIX | {"review.business.2.fact-checker": ended()})

    assert (review_steps(REVIEW, done), review_state(REVIEW, done), open_findings(REVIEW, done)) == ([], "passed", ())
    assert open_points(REVIEW, done) == ("Still long.",)


def test_after_the_last_fix_only_the_fact_checker_reads():
    done = WRITTEN | FIRST_FINDINGS | FIRST_FIX | reviewed(1, facts=("Wrong.",)) | SECOND_FIX

    assert keys(done) == ["review.business.2.fact-checker"]


@pytest.mark.parametrize("first, earlier", [
    (("Too long.", "Too vague."), "Too long.\nToo vague."),
    ((), "none"),
])
def test_on_the_second_look_the_prose_reviewer_is_handed_its_first_points(first, earlier):
    looked = {"review.business.0.prose-reviewer": ended(*first, conversation="first-look"),
              "review.business.0.fact-checker": ended("Wrong.")}

    prose, facts = review_steps(REVIEW, WRITTEN | looked | FIRST_FIX)

    assert (prose.input, prose.conversation) == (f"Review the report.\nEarlier points:\n{earlier}", "first-look")
    assert (facts.input, facts.conversation) == ("Review the report.", None)

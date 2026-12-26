from check_set.measures import ReviewFinding, ReviewKey, review_findings, review_key


def step(key, *findings):
    return {"key": key, "status": "done", "findings": list(findings)}


def test_a_review_key_gives_subject_round_and_reviewer():
    assert review_key("review.business.1.fact-checker") == ReviewKey("business", 1, "fact-checker")
    assert review_key("fix.business.1") is None
    assert review_key("write.business") is None


def test_a_call_subject_keeps_its_dot():
    key = review_key("review.calls.FY2026Q1.0.prose-reviewer")

    assert key == ReviewKey("calls.FY2026Q1", 0, "prose-reviewer")


def test_a_finding_gives_its_key_and_rule():
    steps = [step("write.calls.FY2026Q1", "not a review: 1: source: ignored"),
             step("review.calls.FY2026Q1.2.fact-checker", "calls/FY2026Q1: 4: source: the release says 3%: fix")]

    assert review_findings(steps) == [ReviewFinding(2, "fact-checker", "calls/FY2026Q1", "source")]


def test_an_unreadable_finding_counts_as_other():
    steps = [step("review.business.0.prose-reviewer", "the section is unclear", "business: 2: style: too long")]

    assert review_findings(steps) == [
        ReviewFinding(0, "prose-reviewer", None, "other"),
        ReviewFinding(0, "prose-reviewer", "business", "other"),
    ]

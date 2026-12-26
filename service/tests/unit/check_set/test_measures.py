from check_set.measures import ReviewFinding, ReviewKey, review_findings, review_key, section_results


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


def section(key, state="passed"):
    return {"item": f"section:{key}", "kind": "section", "state": state, "level": None, "findings": []}


def named(number, key="business"):
    return ReviewFinding(number, "prose-reviewer", key, "clarity")


def test_a_section_no_finding_names_passed_at_once():
    findings = [named(0, "risks"), ReviewFinding(0, "prose-reviewer", None, "other")]

    assert section_results([section("business")], findings) == {"business": "at_once"}


def test_a_section_named_only_in_round_0_passed_after_one_fix():
    assert section_results([section("business")], [named(0)]) == {"business": "after_one_fix"}


def test_a_section_named_in_round_1_passed_after_two_fixes():
    assert section_results([section("business")], [named(0), named(1)]) == {"business": "after_two_fixes"}


def test_a_section_with_findings_at_the_end_is_reported():
    items = [section("business", "has_findings"), section("risks")]

    assert section_results(items, [named(2, "risks")]) == {"business": "reported", "risks": "reported"}


def test_a_section_not_stored_is_missing():
    assert section_results([section("business", "missing")], [named(0)]) == {"business": "missing"}


def test_the_verdict_and_calls_older_than_eight_quarters_are_not_measured():
    quarters = [f"calls/FY{year}Q{quarter}" for year in (2024, 2025, 2026) for quarter in (1, 2, 3, 4)]
    items = [section("verdict"), *(section(key) for key in reversed(quarters))]

    assert sorted(section_results(items, [])) == quarters[-8:]

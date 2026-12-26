from dataclasses import replace
from datetime import timedelta

import pytest

from solidus.kernel.facade import calling_run, RunCaller
from solidus.research_items.ports.facade import Finding, ItemRefused
from solidus.research_items.usecases.facade import (
    close_sections,
    note_open_points,
    ResearchService,
    withhold_sections,
)

KEYS = ("business", "customers")
FINDING = "fact-checker: business: 1: source: not there"


def save(ports, key, body="It sells shoes."):
    ResearchService(ports).save_section(company="MINI", key=key, body=body)


def saved(ports):
    return {section.key: section for section in ports.research.sections("MINI")}


def test_a_named_section_gets_the_findings_and_is_not_passed(ports):
    save(ports, "business")
    before = saved(ports)["business"]
    later = replace(ports, now=lambda: ports.now() + timedelta(days=1))

    withheld = withhold_sections(later, "MINI", KEYS, [
        "fact-checker: business: 1: unsupported_claim: the filing says otherwise: see note 2"])

    assert withheld == ("business",)
    assert saved(ports)["business"] == replace(before, status="has_findings", findings=(
        Finding("unsupported_claim", 1, "the filing says otherwise: see note 2"),))


def test_a_finding_naming_no_key_withholds_the_whole_subject(ports):
    save(ports, "business")
    save(ports, "customers")

    withheld = withhold_sections(ports, "MINI", KEYS, ["prose-reviewer: both sections repeat each other"])

    assert withheld == KEYS
    assert [section.findings for section in saved(ports).values()] == [
        (Finding("review", 0, "both sections repeat each other"),)] * 2


def test_a_finding_whose_line_cannot_be_read_stays_with_its_section(ports):
    save(ports, "business")
    save(ports, "customers")

    withheld = withhold_sections(ports, "MINI", KEYS, ["prose-reviewer: customers: 2-3: clarity: explain the term"])

    assert withheld == ("customers",)
    assert saved(ports)["customers"].findings == (Finding("review", 0, "2-3: clarity: explain the term"),)


def test_a_section_no_finding_names_stays_passed(ports):
    save(ports, "business")
    save(ports, "customers")

    withheld = withhold_sections(ports, "MINI", KEYS, ["prose-reviewer: customers: 2: wordy: cut it"])

    assert withheld == ("customers",)
    assert (saved(ports)["business"].status, saved(ports)["business"].findings) == ("passed", ())


def test_a_finding_is_added_once_and_a_key_not_saved_is_passed_over(ports):
    save(ports, "business")
    findings = ["prose-reviewer: business: 1: wordy: cut it", "fact-checker: business: 1: wordy: cut it",
                "customers: 1: wordy: cut it"]

    withhold_sections(ports, "MINI", KEYS, findings)
    withheld = withhold_sections(ports, "MINI", KEYS, findings)

    assert withheld == ("business",)
    assert saved(ports)["business"].findings == (Finding("wordy", 1, "cut it"),)
    assert list(saved(ports)) == ["business"]


def save_in_run(ports, run_id, key, body="It sells shoes."):
    token = calling_run.set(RunCaller(run_id, "cut.business"))
    try:
        return ResearchService(ports).save_section(company="MINI", key=key, body=body)
    finally:
        calling_run.reset(token)


def cut_in_run_7(ports):
    save_in_run(ports, 7, "business")
    withhold_sections(ports, "MINI", KEYS, [FINDING])


def test_a_cut_is_not_shown_as_passed_until_it_is_closed(ports):
    cut_in_run_7(ports)

    answered = save_in_run(ports, 7, "business", "It sells boots.")

    assert answered["status"] == "passed"
    assert saved(ports)["business"].status == "has_findings"
    assert [finding.rule for finding in saved(ports)["business"].findings] == ["unread"]

    assert close_sections(ports, "MINI", KEYS, [FINDING], []) == ()
    assert (saved(ports)["business"].status, saved(ports)["business"].findings) == ("passed", ())
    assert dict(saved(ports)["business"].fields) == {}


def test_a_section_the_cut_never_saved_stays_withheld(ports):
    cut_in_run_7(ports)

    assert close_sections(ports, "MINI", KEYS, [FINDING], []) == ("business",)


def test_text_still_broken_after_the_repair_stays_withheld_and_says_why(ports):
    cut_in_run_7(ports)
    save_in_run(ports, 7, "business")

    withheld = close_sections(ports, "MINI", KEYS, [FINDING], [], ["business: 1: broken: no subject"])

    assert withheld == ("business",)
    assert saved(ports)["business"].findings == (Finding("broken", 1, "no subject"),)


def test_a_cut_made_before_sections_were_held_is_held_when_found_broken(ports):
    save_in_run(ports, 7, "business")

    withhold_sections(ports, "MINI", KEYS, ["business: 1: broken: no subject"], already_cut=True)
    assert saved(ports)["business"].status == "has_findings"
    save_in_run(ports, 7, "business", "The company sells shoes.")

    assert close_sections(ports, "MINI", KEYS, [FINDING], []) == ()


def test_a_later_run_that_writes_the_section_is_not_held(ports):
    cut_in_run_7(ports)

    save_in_run(ports, 8, "business")

    assert saved(ports)["business"].status == "passed"


def test_saving_the_section_again_clears_it(ports):
    save(ports, "business")
    withhold_sections(ports, "MINI", KEYS, ["prose-reviewer: business: 1: wordy: cut it"])

    save(ports, "business", "It sells boots.")

    assert (saved(ports)["business"].status, saved(ports)["business"].findings) == ("passed", ())


POINT = "business: 2: clarity: explain the term"


def test_a_section_withheld_for_prose_points_only_passes_when_closed(ports):
    save(ports, "business")
    before = saved(ports)["business"]
    withhold_sections(ports, "MINI", KEYS, [f"prose-reviewer: {POINT}"])

    withheld = close_sections(ports, "MINI", KEYS, [], [POINT])

    assert withheld == ()
    assert saved(ports)["business"] == replace(
        before, fields={"open_points": [{"rule": "clarity", "line": 2, "text": "explain the term"}]})


def test_closing_keeps_a_section_an_open_finding_names_as_it_was_saved(ports):
    save(ports, "business")
    withhold_sections(ports, "MINI", KEYS, ["fact-checker: business: 1: source: wrong"])

    withheld = close_sections(ports, "MINI", KEYS, ["fact-checker: business: 1: source: wrong"], [])

    assert withheld == ("business",)
    assert saved(ports)["business"].findings == (Finding("source", 1, "wrong"),)


def test_closing_keeps_what_the_service_itself_refuses(ports):
    save(ports, "business", "Sales were $5 billion.")

    withheld = close_sections(ports, "MINI", KEYS, [], [])

    assert withheld == ("business",)
    assert [finding.rule for finding in saved(ports)["business"].findings] == ["unsupported_figure"]


def test_open_points_change_no_state_and_leave_no_trace_once_gone(ports):
    save(ports, "business")

    note_open_points(ports, "MINI", KEYS, [POINT])
    noted = saved(ports)["business"]
    note_open_points(ports, "MINI", KEYS, [])

    assert (noted.status, noted.findings, list(noted.fields)) == ("passed", (), ["open_points"])
    assert saved(ports)["business"].fields == {}


def held_for_repair(ports):
    withhold_sections(ports, "MINI", KEYS, ["business: 1: broken: no subject"], already_cut=True)


def test_a_repair_does_not_stand_in_for_a_cut_that_saved_nothing(ports):
    cut_in_run_7(ports)
    held_for_repair(ports)

    save_in_run(ports, 7, "business", "The company sells shoes.")

    assert close_sections(ports, "MINI", KEYS, [FINDING], []) == ("business",)


def test_a_repair_that_adds_a_figure_is_refused_and_the_text_kept(ports):
    cut_in_run_7(ports)
    save_in_run(ports, 7, "business", "Sales of $3 million fell.")
    held_for_repair(ports)

    with pytest.raises(ItemRefused) as refused:
        save_in_run(ports, 7, "business", "Sales of $3 million fell by 4%.")

    assert refused.value.reasons == (
        "a repair adds no figure, and the section did not hold 4% before; write it without that",)
    assert saved(ports)["business"].body == "Sales of $3 million fell."
    save_in_run(ports, 7, "business", "The company's sales of $3 million fell.")
    assert saved(ports)["business"].body == "The company's sales of $3 million fell."


def test_a_repair_of_a_section_cut_before_sections_were_held_adds_no_figure_either(ports):
    save_in_run(ports, 7, "business")
    held_for_repair(ports)

    with pytest.raises(ItemRefused):
        save_in_run(ports, 7, "business", "It sells 4% more shoes.")

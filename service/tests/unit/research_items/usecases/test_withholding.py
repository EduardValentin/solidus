from dataclasses import replace
from datetime import timedelta

from solidus.research_items.ports.facade import Finding
from solidus.research_items.usecases.facade import (
    close_sections,
    note_open_points,
    ResearchService,
    withhold_sections,
)

KEYS = ("business", "customers")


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

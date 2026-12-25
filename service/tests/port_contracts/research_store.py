from dataclasses import replace
from datetime import UTC, date, datetime

from solidus.research_items.ports.facade import Finding, Judgment, JudgmentTarget, Section, Source, Stamp

ALFA = "ALFA"
BRAV = "BRAV"
COMPANIES = (ALFA, BRAV)
STAMP = Stamp(date(2025, 5, 31), 2025)
SAVED_AT = datetime(2026, 11, 19, 9, 30, tzinfo=UTC)
LATER = datetime(2026, 12, 25, 18, 0, tzinfo=UTC)

SECTION = Section(
    ALFA, "business", "Business", "Alfa sells 2 things.\n", {"answers": ["yes"], "count": 2},
    "has_findings", (Finding("heading", 2, "a section holds no heading"),), STAMP, 7, SAVED_AT)
JUDGMENT = Judgment(
    ALFA, JudgmentTarget("line", "line_item:revenue"), "watch", "Revenue fell.",
    (Source("figure", "line_item:revenue:FY", "note 7"), Source("table", "income_statement", "")),
    "passed", (), STAMP, None, SAVED_AT, LATER)


def test_a_section_comes_back_as_it_was_saved(research_store):
    research_store.save_section(SECTION)

    assert research_store.sections(ALFA) == [SECTION]


def test_a_judgment_comes_back_as_it_was_saved(research_store):
    research_store.save_judgment(JUDGMENT)

    assert research_store.judgments(ALFA) == [JUDGMENT]


def test_confirming_changes_only_the_stamp_and_the_time_of_confirmation(research_store):
    unconfirmed = replace(JUDGMENT, confirmed_at=None)
    other = replace(JUDGMENT, company=BRAV, confirmed_at=None)
    research_store.save_judgment(unconfirmed)
    research_store.save_judgment(other)
    stamp = Stamp(date(2025, 8, 31), 2026)

    confirmed = research_store.confirm_judgment(ALFA, JUDGMENT.target, stamp, LATER)

    assert confirmed == replace(unconfirmed, stamp=stamp, confirmed_at=LATER)
    assert research_store.judgments(ALFA) == [confirmed]
    assert research_store.judgments(BRAV) == [other]


def test_confirming_a_judgment_that_is_not_stored_stores_nothing(research_store):
    assert research_store.confirm_judgment(ALFA, JUDGMENT.target, STAMP, LATER) is None
    assert research_store.judgments(ALFA) == []


def test_saving_a_key_again_replaces_the_section(research_store):
    research_store.save_section(SECTION)
    again = replace(SECTION, body="New.", fields={}, status="passed", findings=(), run_id=None, saved_at=LATER)

    research_store.save_section(again)

    assert research_store.sections(ALFA) == [again]


def test_a_new_judgment_on_the_same_target_replaces_the_old(research_store):
    research_store.save_judgment(JUDGMENT)
    again = replace(JUDGMENT, level="fine", text="Revenue grew.", saved_at=LATER, confirmed_at=None)

    research_store.save_judgment(again)

    assert research_store.judgments(ALFA) == [again]


def test_items_of_other_keys_targets_and_companies_are_kept_apart(research_store):
    risks = replace(SECTION, key="risks", title="Risks")
    other_section = replace(SECTION, company=BRAV)
    statement = replace(JUDGMENT, target=JudgmentTarget("statement", "line_item:revenue"))
    other_judgment = replace(JUDGMENT, company=BRAV)
    for section in (risks, SECTION, other_section):
        research_store.save_section(section)
    for judgment in (statement, JUDGMENT, other_judgment):
        research_store.save_judgment(judgment)

    assert research_store.sections(ALFA) == [SECTION, risks]
    assert research_store.sections(BRAV) == [other_section]
    assert research_store.judgments(ALFA) == [JUDGMENT, statement]
    assert research_store.judgments(BRAV) == [other_judgment]


def test_a_company_with_nothing_saved_has_no_items(research_store):
    assert research_store.sections(ALFA) == []
    assert research_store.judgments(ALFA) == []

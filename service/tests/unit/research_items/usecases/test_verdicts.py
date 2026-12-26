from dataclasses import replace
from datetime import timedelta, timezone

import pytest

from fakes.verdict_inputs import SETTLED_AT, SETTLED_PROJECTION
from solidus.companies.ports.facade import NotFound
from solidus.research_items.ports.facade import ItemRefused
from solidus.research_items.usecases.facade import ResearchService, VERDICT_QUESTIONS

ASKED = [f"**{question}** Yes." for question in VERDICT_QUESTIONS]
PARAGRAPHS = [*ASKED[:5], "**Judgment:** the business is sound.", *ASKED[5:], "**Judgment:** the team is sound."]
BODY = "\n\n".join(PARAGRAPHS)
UNSUPPORTED = BODY.replace("Yes.", "Revenue was $901 million.", 1)


@pytest.fixture
def service(ports):
    return ResearchService(ports)


def save(service, **changes):
    arguments = {"company": "mini", "business_fundamentals": "passes", "management": "passes", "body": BODY, **changes}
    return service.save_verdict(**arguments)


def refusals(service, **changes):
    with pytest.raises(ItemRefused) as refused:
        save(service, **changes)
    return refused.value.reasons


def project(ports, **changes):
    ports.verdict_inputs.by_company["MINI"] = replace(SETTLED_PROJECTION, **changes)


def test_the_conclusion_is_computed_and_never_accepted(ports, service):
    answer = save(service)
    assert answer == {
        "item": "section:verdict", "title": "Verdict", "status": "passed", "findings": [],
        "words": len(BODY.split()), "word_limit": 900, "period_end": "2026-06-28", "annual_fiscal_year": 2025,
        "business_fundamentals": "passes", "management": "passes", "conclusion": "investable",
    }
    (stored,) = ports.research.sections("MINI")
    assert dict(stored.fields) == {
        "business_fundamentals": "passes", "management": "passes", "conclusion": "investable",
        "lens": "compounder", "projection_settled_at": "2026-12-05T09:00:00+00:00",
    }
    assert save(service, management="fails")["conclusion"] == "uninvestable"
    with pytest.raises(TypeError):
        save(service, conclusion="investable")


def test_the_settling_moment_is_stored_in_utc(ports, service):
    local = SETTLED_AT.astimezone(timezone(timedelta(hours=3)))
    project(ports, settled_at=local, changed_at=local)
    save(service)
    (stored,) = ports.research.sections("MINI")
    assert stored.fields["projection_settled_at"] == "2026-12-05T09:00:00+00:00"


def test_a_projection_that_is_not_settled_is_refused(ports, service):
    project(ports, state="proposed", settled_at=None)
    assert refusals(service) == ("MINI's projection is not settled; settle it with the company's assistant first",)
    project(ports, state="changed_since_settled")
    assert refusals(service) == (
        "MINI's projection was changed after it was settled on 2026-12-05; settle it again first",)
    ports.verdict_inputs.by_company.clear()
    assert refusals(service) == ("MINI has no projection; propose and settle one first",)
    assert ports.research.sections("MINI") == []


def test_a_missing_question_is_refused_and_named(ports, service):
    body = "\n\n".join(each for each in PARAGRAPHS if each != ASKED[2])
    assert refusals(service, body=body) == (
        'the body lacks the question "Does profit turn into cash?"; open a paragraph with it in bold',)
    assert ports.research.sections("MINI") == []


def test_every_reason_is_listed_at_once(ports, service):
    ports.verdict_inputs.by_company.clear()
    body = "\n\n".join([*PARAGRAPHS[1:-1], "See [[panel:12]]."])
    assert refusals(service, business_fundamentals="maybe", management="", body=body) == (
        "business_fundamentals is maybe; use passes or fails",
        "management is ; use passes or fails",
        "MINI has no projection; propose and settle one first",
        f'the body lacks the question "{VERDICT_QUESTIONS[0]}"; open a paragraph with it in bold',
        "the body lacks the line **Judgment:** after the tenth question",
        "line 21: a panel reference stands alone on its line, written [[panel:<id>]]",
    )


def test_an_unknown_company_is_not_found(service):
    with pytest.raises(NotFound):
        save(service, company="nope")


def test_an_unsupported_figure_gives_has_findings(service):
    answer = save(service, body=UNSUPPORTED)
    assert (answer["status"], [finding["rule"] for finding in answer["findings"]]) == (
        "has_findings", ["unsupported_figure"])


def test_saving_again_replaces_the_verdict(ports, service):
    save(service)
    save(service, business_fundamentals="fails")
    assert [section.fields["conclusion"] for section in ports.research.sections("MINI")] == ["uninvestable"]


def test_a_body_of_900_words_passes_and_901_is_a_finding(service):
    padded = BODY + " word" * (900 - len(BODY.split()))
    assert (save(service, body=padded)["words"], save(service, body=padded)["status"]) == (900, "passed")
    answer = save(service, body=f"{padded} word")
    assert (answer["status"], [finding["rule"] for finding in answer["findings"]]) == ("has_findings", ["too_long"])

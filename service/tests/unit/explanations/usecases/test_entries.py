import re

from solidus.explanations.ports.facade import ENTRY_KINDS
from solidus.explanations.usecases.facade import entries
from solidus.kernel.facade import BREAKDOWN_NAMES, METRIC_NAMES, REGISTRY

WORD_LIMIT = 60
NUMBER = re.compile(r"[0-9%]")
VERDICT_WORD = re.compile(r"\b(good|bad|healthy|strong|weak|ideal|should)\b", re.IGNORECASE)
TERM_KEYS = {
    "breakdown": set(BREAKDOWN_NAMES),
    "source": {"text_figure", "kpi", "projection"},
    "panel_type": {"line", "bar", "bar_line", "table", "figure", "assumption_actual", "built_table"},
    "judgment_level": {"fine", "watch", "concern"},
    "status": {
        "resolved", "computed", "unmapped", "mismatch", "not_reported", "projected",
        "ahead", "on_track", "behind", "no_data", "needs_renewal",
    },
}


def _stored():
    return [(f"{kind}/{key}", found) for kind in ENTRY_KINDS for key, found in entries(kind).items()]


def _texts(found):
    return [text for text in (found.what, found.why_it_matters, found.watch_out) if text is not None]


def _sentences(text):
    return [sentence for sentence in re.split(r"(?<=[.!?])\s+", text.strip()) if sentence]


def _is_whole_sentences(text, at_most):
    return text.endswith(".") and len(_sentences(text)) <= at_most


def test_no_entry_is_longer_than_60_words():
    too_long = [name for name, found in _stored() if len(" ".join(_texts(found)).split()) > WORD_LIMIT]
    assert too_long == []


def test_what_has_one_or_two_sentences_and_the_others_one():
    broken = [
        f"{name}: {text}"
        for name, found in _stored()
        for text, at_most in ((found.what, 2), (found.why_it_matters, 1), (found.watch_out, 1))
        if text is not None and not _is_whole_sentences(text, at_most)
    ]
    assert broken == []


def test_no_entry_states_a_number_or_a_verdict_word():
    broken = [
        f"{name}: {text}"
        for name, found in _stored()
        for text in _texts(found)
        if NUMBER.search(text) or VERDICT_WORD.search(text)
    ]
    assert broken == []


def test_every_stored_entry_says_why_it_matters():
    assert [name for name, found in _stored() if not found.why_it_matters] == []


def test_every_line_item_has_an_entry_and_no_other_name_has():
    assert set(entries("line_item")) == set(REGISTRY)


def test_every_metric_has_an_entry_and_no_other_name_has():
    assert set(entries("metric")) == set(METRIC_NAMES)


def test_a_measure_the_company_does_not_report_says_so():
    reported = {"eps", "effective_tax_rate_pct"}
    silent = [
        name
        for name, found in entries("metric").items()
        if name not in reported and "does not report" not in (found.watch_out or "")
    ]
    assert silent == []


def test_every_panel_type_level_status_breakdown_and_source_has_an_entry():
    assert {kind: set(entries(kind)) for kind in TERM_KEYS} == TERM_KEYS
    assert [f"{kind}/{key}" for kind in TERM_KEYS for key, found in entries(kind).items() if not found.label] == []

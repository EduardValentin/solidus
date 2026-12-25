from contextlib import closing
from dataclasses import replace
from datetime import date, timedelta

import pytest

from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import calling_run, Company, RunCaller
from solidus.research_items.ports.facade import ItemRefused, JudgmentTarget, Source, Stamp
from solidus.research_items.usecases.facade import ResearchService, target_refusals

SOURCE = {"kind": "table", "ref": "balance_sheet", "note": "the latest year"}


def save(ports, target="statement:balance_sheet", level="watch", text="Debt is rising.", sources=(SOURCE,),
         company="mini"):
    return ResearchService(ports).save_judgment(
        company=company, target=target, level=level, text=text, sources=list(sources))


def confirm(ports, target="statement:balance_sheet", company="mini"):
    return ResearchService(ports).confirm_judgment(company=company, target=target)


def reasons_of(action, *args, **kwargs):
    with pytest.raises(ItemRefused) as refused:
        action(*args, **kwargs)
    return refused.value.reasons


def later(ports):
    return replace(ports, now=lambda moment=ports.now(): moment + timedelta(days=90))


def new_quarter(ports):
    with closing(ports.storage.open()) as store, store.transaction():
        values = store.line_item_values("MINI")
        newest = next(value for value in values if value.period_type == "Q" and value.fiscal_quarter == 1)
        store.replace_values("MINI", [*values, replace(newest, fiscal_quarter=3, period_end=date(2026, 9, 28))])


def test_a_judgment_is_saved_with_its_sources(ports):
    assert save(ports) == {
        "item": "judgment:statement:balance_sheet", "title": "Balance sheet", "level": "watch", "status": "passed",
        "findings": [], "words": 3, "word_limit": 80, "period_end": "2026-06-28", "annual_fiscal_year": 2025,
    }
    (stored,) = ports.research.judgments("MINI")
    assert stored.sources == (Source("table", "balance_sheet", "the latest year"),)
    assert (stored.text, stored.saved_at, stored.confirmed_at, stored.run_id) == (
        "Debt is rising.", ports.now(), None, None)


def test_a_judgment_text_is_checked_and_limited_to_80_words(ports):
    answer = save(ports, text="It invented $901 million. " + "word " * 80)
    assert answer["status"] == "has_findings"
    assert sorted(finding["rule"] for finding in answer["findings"]) == ["too_long", "unsupported_figure"]


def test_a_judgment_without_a_source_is_refused(ports):
    assert reasons_of(save, ports, sources=()) == ("a judgment needs at least one source",)
    assert ports.research.judgments("MINI") == []


def test_every_wrong_input_is_refused_at_once(ports):
    reasons = reasons_of(save, ports, target="page:one", level="bad", text=" ", sources=())
    assert reasons == (
        "level bad is not a level; use one of fine, watch, concern",
        "target page:one is not a target; write statement:<key>, line:<source>:<name>, panel:<id> or kpi:<name>",
        "text is empty; write the judgment's text",
        "a judgment needs at least one source",
    )


def test_a_source_the_service_cannot_find_is_refused(ports):
    with closing(ports.storage.open()) as store, store.transaction():
        store.add_document("PEER", "web", "", None, "PEER/web/call.md")
    sources = [
        {"kind": "figure", "ref": "line_item:goodwill:FY"},
        {"kind": "figure", "ref": "line_item:revenue"},
        {"kind": "figure", "ref": "line_item:revenue:H1"},
        {"kind": "document", "ref": "PEER/web/call.md"},
        {"kind": "document", "ref": "MINI/web/missing.md"},
        {"kind": "table", "ref": "quarter_results FY2026Q1"},
        {"kind": "page", "ref": "balance_sheet"},
        {"ref": "balance_sheet"},
        {"kind": "table"},
    ]
    not_found = "is not a figure, a saved document or a table of MINI"
    kind = "kind must be one of figure, document, table"
    assert reasons_of(save, ports, sources=sources) == (
        f"source 1: line_item:goodwill:FY {not_found}",
        f"source 2: line_item:revenue {not_found}",
        f"source 3: line_item:revenue:H1 {not_found}",
        f"source 4: PEER/web/call.md {not_found}",
        f"source 5: MINI/web/missing.md {not_found}",
        f"source 6: quarter_results FY2026Q1 {not_found}",
        f"source 7: {kind}",
        f"source 8: {kind}",
        f"source 9: an empty ref {not_found}",
    )


def test_a_figure_a_document_and_a_table_are_found_as_sources(ports):
    with closing(ports.storage.open()) as store, store.transaction():
        store.add_document("MINI", "web", "", None, "MINI/web/call.md")
    save(ports, sources=[
        {"kind": "figure", "ref": "line_item:revenue:TTM"},
        {"kind": "document", "ref": "MINI/web/call.md", "note": "note 7"},
        {"kind": "table", "ref": "quarter_results"},
    ])
    (stored,) = ports.research.judgments("MINI")
    assert [(source.kind, source.note) for source in stored.sources] == [
        ("figure", ""), ("document", "note 7"), ("table", "")]


@pytest.mark.parametrize("target, stored", [
    ("statement:cash_spent", JudgmentTarget("statement", "cash_spent")),
    ("line:line_item:revenue", JudgmentTarget("line", "line_item:revenue")),
    ("panel:12", JudgmentTarget("panel", "12")),
])
def test_each_target_kind_is_read_from_its_text(ports, target, stored):
    answer = save(ports, target=target)
    assert answer["item"] == f"judgment:{target}"
    assert answer["title"] == ("How cash was spent" if stored.kind == "statement" else stored.name)
    assert [judgment.target for judgment in ports.research.judgments("MINI")] == [stored]
    assert target_refusals(ports, "MINI", target) == []


@pytest.mark.parametrize("target", [
    "statement", "statement:", "line:revenue", "line:line_item:", "panel:one", "kpi:", "page:1", ""])
def test_a_text_that_is_no_target_is_refused(ports, target):
    assert target_refusals(ports, "MINI", target) == [
        f"target {target} is not a target; write statement:<key>, line:<source>:<name>, panel:<id> or kpi:<name>"]


def test_a_statement_that_is_no_standard_judgment_is_refused_with_the_keys(ports):
    assert reasons_of(save, ports, target="statement:notes") == (
        "statement notes is not a standard judgment; use one of income_statement, balance_sheet, "
        "cash_flow_statement, debt_and_footnotes, accounting_choices, cash_spent, working_capital_and_inventory, "
        "insider_transactions, guidance_against_results",)


@pytest.mark.parametrize("target, figure", [
    ("line:line_item:goodwill", "line_item:goodwill"),
    ("line:guess:revenue", "guess:revenue"),
    ("kpi:store_count", "kpi:store_count"),
])
def test_a_line_the_company_lacks_is_refused(ports, target, figure):
    sentence = f"MINI has no figure {figure}; list them with list_figures"
    assert reasons_of(save, ports, target=target) == (sentence,)
    assert target_refusals(ports, "MINI", target) == [sentence]


def test_an_unknown_company_has_no_judgment_to_save_or_confirm(ports):
    for action in (save, confirm):
        with pytest.raises(NotFound, match="^NOPE is not loaded; load it with request_load first$"):
            action(ports, company="nope")


def test_a_company_with_no_period_is_refused(ports):
    with closing(ports.storage.open()) as store, store.transaction():
        store.upsert_company(Company("NEW", "0000000003", "New Corp", "1231"), ports.now())
    sentence = "NEW has no reported period yet; refresh it first"
    assert reasons_of(save, ports, company="NEW", target="panel:1") == (sentence,)
    assert reasons_of(confirm, ports, company="NEW") == (sentence,)


def test_a_new_judgment_on_the_same_target_replaces_the_old(ports):
    save(ports)
    confirm(ports)
    save(ports, level="concern", text="Debt doubled.")
    assert [(each.level, each.text, each.confirmed_at) for each in ports.research.judgments("MINI")] == [
        ("concern", "Debt doubled.", None)]


def test_confirming_restamps_and_keeps_the_text(ports):
    token = calling_run.set(RunCaller(run_id=7, step="write"))
    try:
        save(ports)
    finally:
        calling_run.reset(token)
    (saved,) = ports.research.judgments("MINI")
    new_quarter(ports)
    answer = confirm(later(ports))
    assert (answer["period_end"], answer["level"], answer["confirmed_at"]) == (
        "2026-09-28", "watch", later(ports).now().isoformat())
    assert ports.research.judgments("MINI") == [
        replace(saved, stamp=Stamp(date(2026, 9, 28), 2025), confirmed_at=later(ports).now())]


def test_confirming_twice_changes_nothing_further(ports, monkeypatch):
    save(ports)
    first = confirm(ports)
    monkeypatch.setattr(ports.research, "confirm_judgment", lambda *args: pytest.fail("wrote again"))
    assert confirm(later(ports)) == first


def test_confirming_keeps_a_judgment_saved_while_it_was_confirmed(ports, monkeypatch):
    save(ports)
    read = ports.research.judgments

    def read_then_save_again(company):
        monkeypatch.setattr(ports.research, "judgments", read)
        found = read(company)
        save(ports, level="concern", text="Debt doubled.", sources=[{"kind": "table", "ref": "quarter_results"}])
        return found

    monkeypatch.setattr(ports.research, "judgments", read_then_save_again)
    answer = confirm(ports)

    (stored,) = read("MINI")
    assert (stored.level, stored.text, stored.sources, stored.confirmed_at) == (
        "concern", "Debt doubled.", (Source("table", "quarter_results", ""),), ports.now())
    assert (answer["level"], answer["words"]) == ("concern", 2)


def test_confirming_a_judgment_that_is_gone_when_it_is_written_is_refused(ports, monkeypatch):
    save(ports)
    monkeypatch.setattr(ports.research, "confirm_judgment", lambda *args: None)
    assert reasons_of(confirm, ports) == (
        "MINI has no judgment on statement:balance_sheet; save one with save_judgment",)


@pytest.mark.parametrize("target", ["statement:cash_spent", "line:line_item:goodwill"])
def test_confirming_a_target_with_no_judgment_is_refused(ports, target):
    assert reasons_of(confirm, ports, target=target) == (
        f"MINI has no judgment on {target}; save one with save_judgment",)


def test_confirming_a_text_that_is_no_target_is_refused(ports):
    assert reasons_of(confirm, ports, target="page:1") == tuple(target_refusals(ports, "MINI", "page:1"))


def off_page(panel):
    return f"panel {panel} is not on MINI's page; list its panels with company_layout"


@pytest.mark.parametrize("panel", ["999999", "012"])
def test_a_judgment_on_an_unknown_panel_is_refused(ports, panel):
    assert reasons_of(save, ports, target=f"panel:{panel}") == (off_page(panel),)
    assert target_refusals(ports, "MINI", f"panel:{panel}") == [off_page(panel)]
    assert ports.research.judgments("MINI") == []


def test_confirming_a_judgment_on_a_removed_panel_is_refused(ports):
    save(ports, target="panel:12")

    assert reasons_of(confirm, replace(ports, panels_of=lambda company: ()), target="panel:12") == (off_page("12"),)
    assert ports.research.judgments("MINI")[0].confirmed_at is None


def test_the_panels_are_asked_only_for_a_panel_target(ports):
    asking = replace(ports, panels_of=lambda company: pytest.fail("asked for the panels"))

    save(asking)
    confirm(asking)

import json
from contextlib import closing

import pytest

from solidus.collection.usecases.breakdowns import propose_breakdown
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.mappings import propose_mapping
from support.mini_company import add_annual_report_for_2026, MINI_ACCESSION

ITEM = "short_term_investments"
TAG = "mini:TreasuryBillsCurrent"
FORMULA = "us-gaap:GrossProfit - us-gaap:SellingGeneralAndAdministrativeExpense"


def approve(context, item=ITEM, expression=TAG):
    result = propose_mapping(context, ticker="MINI", line_item=item, expression=expression,
                             fiscal_year_from=2025, fiscal_year_to=2025)
    assert result.accepted


def current(context, item=ITEM):
    with closing(context.read_store()) as reader:
        return next(v for v in reader.line_item_values("MINI", 2026)
                    if v.line_item == item and v.period_type == "FY")


@pytest.mark.parametrize("item,expression,expected", [(ITEM, TAG, 200), ("operating_income", FORMULA, 150)])
def test_a_company_rule_closes_the_next_year_and_keeps_the_approved_range(collected_mini, mini_sec,
                                                                         item, expression, expected):
    approve(collected_mini, item, expression)
    add_annual_report_for_2026(mini_sec)

    for _ in range(2):
        receipt = collect_company(collected_mini, ticker="MINI")

        assert receipt.reason is None
        assert current(collected_mini, item).value == expected
        with closing(collected_mini.read_store()) as reader:
            assert [(m.fiscal_year_from, m.fiscal_year_to, m.origin) for m in reader.mappings("MINI")] == [
                (2025, 2025, "agent"), (2026, 2026, "company_rule")]
            assert not reader.mapping_examples("OTHER")


@pytest.mark.parametrize("file,old,new", [
    ("lab", "Treasury bills", "Long-term investments"),
    ("htm", ">200</mini:Treasury", ">201</mini:Treasury"),
    ("htm", "mini:TreasuryBillsCurrent", "mini:Different"),
])
def test_changed_or_conflicting_sources_do_not_extend_a_rule(collected_mini, mini_sec, file, old, new):
    approve(collected_mini)
    folder = add_annual_report_for_2026(mini_sec)
    path = folder / f"mini-20251231_{file}.xml"
    path.write_text(path.read_text().replace(old, new))

    receipt = collect_company(collected_mini, ticker="MINI")

    assert receipt.reason is None
    assert current(collected_mini).value is None
    with closing(collected_mini.read_store()) as reader:
        assert len(reader.mappings("MINI")) == 1


def test_a_time_limited_company_breakdown_keeps_its_member_selection_and_names(context_mini, mini_sec):
    members = [{"name": "Northern", "tags": ["mini:NorthMember"]},
               {"name": "Southern", "tags": ["mini:SouthMember"]}]
    assert propose_breakdown(context_mini, ticker="MINI", name="segments", members=members,
                             fiscal_year_from=2025, fiscal_year_to=2025).accepted
    add_annual_report_for_2026(mini_sec)

    receipt = collect_company(context_mini, ticker="MINI")

    assert receipt.chosen_breakdowns == ["segments"]
    with closing(context_mini.read_store()) as reader:
        assert [(f.member, f.value) for f in reader.breakdown_figures("MINI") if f.fiscal_year == 2026] == [
            ("Northern", 700), ("Southern", 300)]


def test_a_ticker_reassigned_to_a_new_issuer_cannot_inherit_the_original_company(collected_mini, mini_sec):
    approve(collected_mini)
    path = mini_sec / "submissions.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "cik": "0000000003"}))
    (mini_sec / "company_tickers.json").write_text(json.dumps({
        "0": {"cik_str": 3, "ticker": "MINI", "title": "New issuer"}}))

    receipt = collect_company(collected_mini, ticker="MINI")

    assert receipt.status == "failed" and "different SEC issuer" in receipt.reason
    with closing(collected_mini.read_store()) as reader:
        assert reader.known_company("MINI").company.cik == "0000000002"
        assert [m.expression for m in reader.mappings("MINI")] == [TAG]


def test_a_later_revision_that_changes_the_caption_reopens_the_gap(collected_mini, mini_sec):
    approve(collected_mini)
    folder = add_annual_report_for_2026(mini_sec)
    collect_company(collected_mini, ticker="MINI")
    assert current(collected_mini).value == 200
    labels = folder / "mini-20251231_lab.xml"
    labels.write_text(labels.read_text().replace("Treasury bills", "Long-term investments"))

    collect_company(collected_mini, ticker="MINI")

    assert current(collected_mini).value is None
    assert current(collected_mini).status == "mismatch"


@pytest.mark.parametrize("offer", [False, True])
def test_the_same_standard_tag_is_private_unless_offered_and_verified(context_mini, mini_sec, offer):
    concept = "us-gaap:TreasuryBillsCurrent"
    for path in (mini_sec / MINI_ACCESSION).glob("*.xml"):
        path.write_text(path.read_text().replace(TAG, concept).replace("mini_TreasuryBillsCurrent",
                                                                        "us-gaap_TreasuryBillsCurrent"))
    facts = mini_sec / "company_facts.json"
    payload = json.loads(facts.read_text())
    payload["facts"]["us-gaap"].update(payload["facts"].pop("mini"))
    facts.write_text(json.dumps(payload))
    collect_company(context_mini, ticker="MINI")
    options = {"company_only": False} if offer else {}
    assert propose_mapping(context_mini, ticker="MINI", line_item=ITEM, expression=concept, **options).accepted

    (mini_sec / "company_tickers.json").write_text(json.dumps({
        "0": {"cik_str": 3, "ticker": "OTHER", "title": "Another issuer"}}))
    submissions = mini_sec / "submissions.json"
    submissions.write_text(json.dumps({**json.loads(submissions.read_text()), "cik": "0000000003"}))
    assert collect_company(context_mini, ticker="OTHER").reason is None

    with closing(context_mini.read_store()) as reader:
        [value] = [v for v in reader.line_item_values("OTHER", 2025) if v.line_item == ITEM and v.period_type == "FY"]
        assert value.value == (200 if offer else None)
        assert not reader.mappings("OTHER")
        assert reader.mappings("MINI")[0].company_only is not offer

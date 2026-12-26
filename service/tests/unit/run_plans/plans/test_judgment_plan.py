import re

import pytest

from solidus.run_plans.plans.facade import judge_step, JudgmentPlan
from solidus.run_plans.ports.facade import AgentStep

TARGET = "line:line_item:inventory"
REQUIRED = "request.target is required; write statement:<key>, line:<source>:<name>, panel:<id> or kpi:<name>"


def _plan(reasons=()) -> tuple[JudgmentPlan, list]:
    asked = []

    def target_refusals(company: str, target: str) -> list[str]:
        asked.append((company, target))
        return list(reasons)

    return JudgmentPlan(target_refusals), asked


def test_one_step_judges_the_target():
    plan, _ = _plan()
    request = {"company": "ACME", "target": TARGET}

    assert plan.steps(request, {}) == [AgentStep(
        "judge.line.line_item.inventory", "judgment-analyst", f"Company: ACME\nTask: judge\nTarget: {TARGET}")]
    assert plan.steps(request, {"judge.line.line_item.inventory": None}) == []
    assert (plan.kind, plan.default_budget_usd) == ("judgment", 2.0)


@pytest.mark.parametrize("request_body", [{}, {"target": ""}, {"target": 3}])
def test_a_bad_target_is_refused_with_the_forms(request_body):
    plan, asked = _plan()

    assert plan.refusals("ACME", request_body) == [REQUIRED]
    assert asked == []


def test_a_written_target_is_refused_with_the_reasons_of_the_items():
    plan, asked = _plan(["panel 7 is not on ACME's page"])

    assert plan.refusals("ACME", {"target": "panel:7"}) == ["panel 7 is not on ACME's page"]
    assert asked == [("ACME", "panel:7")]


def test_a_step_key_holds_only_allowed_characters():
    step = judge_step("ACME", "line:breakdown:segments/North America é", "renew", ("summary",))

    assert re.fullmatch(r"[A-Za-z0-9._/-]+", step.key)
    assert step.key == "judge.line.breakdown.segments.North.America.."
    assert step.after == ("summary",)
    assert step.input == "Company: ACME\nTask: renew\nTarget: line:breakdown:segments/North America é"

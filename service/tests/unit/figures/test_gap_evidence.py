from dataclasses import replace

import pytest

from solidus.figures.annual_values import AnnualValues
from solidus.figures.checks import run_checks
from solidus.figures.gap_evidence import apply_gap_evidence
from solidus.kernel.records import GapEvidence
from support.mini_company import MINI_ACCESSION


def _evidence(amount):
    return GapEvidence("operating_income", 2025, "reported", amount, MINI_ACCESSION, MINI_ACCESSION,
                       "report", "hash", f"Operating income was ${amount}.", None, str(amount), "units")


@pytest.mark.parametrize(("amount", "expected", "status"), [(150, 150, "pass"), (400, None, "not_checked")])
def test_a_cited_amount_must_reconcile_with_pretax_income(
    mini_values_with_operating_income, mini_annual, mini_filed, amount, expected, status,
):
    annual = AnnualValues(mini_annual, mini_filed)
    values = [replace(v, expression=None, status="unmapped", value=None)
              if v.line_item == "operating_income" else v for v in mini_values_with_operating_income]
    checks = run_checks(values=values, annual_values=annual)

    result = apply_gap_evidence(values, annual, [_evidence(amount)], checks)

    assert next(v.value for v in result.values if v.line_item == "operating_income" and v.fiscal_year == 2025) == expected
    assert next(c.status for c in result.checks if c.name == "income_bridge" and c.fiscal_year == 2025) == status


def test_a_structured_mapping_supersedes_the_citation(mini_values_with_operating_income, mini_annual, mini_filed):
    annual = AnnualValues(mini_annual, mini_filed)
    values = mini_values_with_operating_income
    checks = run_checks(values=values, annual_values=annual)

    result = apply_gap_evidence(values, annual, [_evidence(400)], checks)

    assert result.values == values and result.checks == checks and not result.applied

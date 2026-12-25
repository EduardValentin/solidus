from collections.abc import Callable, Mapping, Sequence

from solidus.kernel.facade import KpiDefinition, KpiValue, period_name, WrittenPeriod
from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step, StepResult

READER = "kpi-reader"
BY_RULE = "kpis_by_rule"
BY_AGENT = "kpi_reader"

# the last verified value, when there is one
WaitingKpi = tuple[KpiDefinition, WrittenPeriod, KpiValue | None]


class ReadKpisPlan(PlanDefaults):
    """Reads a company's waiting KPIs by rule, then gives the reader agent what the rule left."""

    kind = "read_kpis"
    default_budget_usd = 2.0

    def __init__(self, read_by_rule: Callable[[str], str],
                 waiting: Callable[[str], Sequence[WaitingKpi]]) -> None:
        self._read_by_rule = read_by_rule
        self._waiting = waiting

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if BY_AGENT in done:
            return []
        if BY_RULE not in done:
            return [read_by_rule_step(request["company"], self._read_by_rule)]
        reader = kpi_reader_step(self._waiting(request["company"]))
        return [] if reader is None else [reader]

    def result(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> str:
        lines = [done[key].text for key in (BY_RULE, BY_AGENT) if key in done]
        return "\n".join([*lines, *_missing_lines(self._waiting(request["company"]))])


def read_by_rule_step(company: str, read_by_rule: Callable[[str], str]) -> ServiceStep:
    return ServiceStep(BY_RULE, lambda: read_by_rule(company))


def kpi_reader_step(waiting: Sequence[WaitingKpi]) -> AgentStep | None:
    if not waiting:
        return None
    company = waiting[0][0].company
    blocks = [_block(definition, period, last) for definition, period, last in waiting]
    return AgentStep(BY_AGENT, READER, "\n\n".join([company, *blocks]), (BY_RULE,))


def _block(definition: KpiDefinition, period: WrittenPeriod, last: KpiValue | None) -> str:
    lines = [
        f"name: {definition.name}",
        f"label: {definition.label}",
        f"meaning: {definition.meaning}",
        f"unit: {definition.unit}",
        f"period: {period_name(period.fiscal_year, period.fiscal_quarter)}",
        f"document kind: {definition.where_reported}",
    ]
    if last is not None:
        row = "" if last.row_label is None else f', row "{last.row_label}"'
        lines.append(f"last value in: {last.document}{row}")
    return "\n".join(lines)


def _missing_lines(waiting: Sequence[WaitingKpi]) -> list[str]:
    names: dict[str, list[str]] = {}
    for definition, period, _ in waiting:
        names.setdefault(period_name(period.fiscal_year, period.fiscal_quarter), []).append(definition.name)
    lines = [f"still missing: {', '.join(missing)} for {period}" for period, missing in names.items()]
    return lines or ["every KPI has a value for its latest period"]

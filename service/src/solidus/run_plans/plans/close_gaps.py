from collections.abc import Callable, Mapping, Sequence
from functools import partial

from solidus.kernel.facade import BREAKDOWN_NAMES, COVER_STATEMENT, REGISTRY
from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step, StepResult

COLLECTOR = "data-collector"
SUMMARY = "summary"
GAP_NAMES = frozenset(REGISTRY) | frozenset(BREAKDOWN_NAMES)
GapsOf = Callable[[str], Mapping[str, Sequence]]


class CloseGapsPlan(PlanDefaults):
    """One collector for the company and for each linked peer that has a gap, then what they closed and left.

    `gaps_of` answers as `company_gaps` does; `peers_of` names a company's linked peers."""

    kind = "close_gaps"
    default_budget_usd = 3.0

    def __init__(self, gaps_of: GapsOf, peers_of: Callable[[str], Sequence[str]],
                 recheck: Callable[[str], str]) -> None:
        self._recheck = recheck
        self._gaps_of = gaps_of
        self._peers_of = peers_of

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if SUMMARY in done:
            return []
        tickers = [request["company"], *self._peers_of(request["company"])]
        for ticker in tickers:
            if _key(ticker) in done:
                continue
            gaps = self._gaps_of(ticker)
            if f"recheck.{ticker}" not in done and _names(gaps):
                return [ServiceStep(f"recheck.{ticker}", partial(self._apply_rules, ticker),
                                    label=f"Apply shared collection rules to {ticker}")]
            if lines := _gap_lines(gaps):
                return [AgentStep(_key(ticker), COLLECTOR, "\n".join([ticker, *lines]))]
        return [ServiceStep(SUMMARY, lambda: self._summary(tickers, done))]

    def _apply_rules(self, ticker: str) -> str:
        before = _names(self._gaps_of(ticker))
        self._recheck(ticker)
        left = _names(self._gaps_of(ticker))
        return "\n".join(f"{name}: {'open' if name in left else 'closed'}"
                         for name in dict.fromkeys([*before, *left]))

    def _summary(self, tickers: Sequence[str], done: Mapping[str, StepResult]) -> str:
        lines = []
        for ticker in tickers:
            gaps = self._gaps_of(ticker)
            left = _names(gaps)
            checked = done.get(f"recheck.{ticker}")
            collected = done.get(_key(ticker))
            if collected is None and checked is None and not left:
                continue
            closed = [name for name in _reviewed(checked) if name not in left]
            lines.append(f"{ticker}: closed {_listed(closed)}; left {_listed(left)}")
        return "\n".join(lines) or "No gap is left."


def _gap_lines(gaps: Mapping[str, Sequence]) -> list[str]:
    groups = {}
    for gap in gaps["line_items"]:
        name = gap["line_item"]
        statement = REGISTRY[name].statement
        if statement == COVER_STATEMENT:
            continue
        years = ",".join(map(str, sorted(gap["fiscal_years"], reverse=True)))
        groups.setdefault(statement, []).append(f"{name} ({gap['problem']}) {years}")
    if gaps["breakdowns"]:
        groups["breakdowns"] = gaps["breakdowns"]
    return [f"{group}: {'; '.join(lines)}" for group, lines in groups.items()]


def _reviewed(checked: StepResult | None) -> list[str]:
    if checked is None:
        return []
    names = (line.partition(":")[0] for line in checked.text.splitlines())
    return [name for name in names if name in GAP_NAMES]


def _names(gaps: Mapping[str, Sequence]) -> list[str]:
    return [*(gap["line_item"] for gap in gaps["line_items"]), *gaps["breakdowns"]]


def _key(ticker: str) -> str:
    return f"collect.{ticker}"


def _listed(names: Sequence[str]) -> str:
    return ", ".join(names) or "none"

import re
from collections.abc import Callable, Mapping, Sequence

from solidus.kernel.facade import BREAKDOWN_NAMES, REGISTRY
from solidus.run_plans.plans.defaults import PlanDefaults
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step, StepResult

COLLECTOR = "data-collector"
SUMMARY = "summary"
GAP_NAMES = frozenset(REGISTRY) | frozenset(BREAKDOWN_NAMES)
# `<gap>: closed`, whatever Markdown marks stand around the name
_CLOSED_LINE = re.compile(r"[\W_]*(?:\d+[.)][\W_]*)?([a-z][a-z_]*[a-z])[*_`]*\s*:[*_`\s]*closed\b")

GapsOf = Callable[[str], Mapping[str, Sequence]]


class CloseGapsPlan(PlanDefaults):
    """One collector for the company and for each linked peer that has a gap, then what they closed and left.

    `gaps_of` answers as `company_gaps` does; `peers_of` names a company's linked peers."""

    kind = "close_gaps"
    default_budget_usd = 3.0

    def __init__(self, gaps_of: GapsOf, peers_of: Callable[[str], Sequence[str]]) -> None:
        self._gaps_of = gaps_of
        self._peers_of = peers_of

    def steps(self, request: Mapping[str, object], done: Mapping[str, StepResult]) -> list[Step]:
        if SUMMARY in done:
            return []
        tickers = [request["company"], *self._peers_of(request["company"])]
        collectors = []
        for ticker in tickers:
            if _key(ticker) not in done:
                gaps = self._gap_lines(ticker)
                if gaps:
                    collectors.append(AgentStep(_key(ticker), COLLECTOR, "\n".join([ticker, *gaps])))
        asked = {step.key for step in collectors}
        after = tuple(_key(ticker) for ticker in tickers if _key(ticker) in asked or _key(ticker) in done)
        return [*collectors, ServiceStep(SUMMARY, lambda: self._summary(tickers, done), after)]

    def _gap_lines(self, ticker: str) -> list[str]:
        gaps = self._gaps_of(ticker)
        return [
            *(f"{gap['line_item']}: {gap['problem']}, {', '.join(map(str, gap['fiscal_years']))}"
              for gap in gaps["line_items"]),
            *(f"{name}: no breakdown" for name in gaps["breakdowns"]),
        ]

    def _summary(self, tickers: Sequence[str], done: Mapping[str, StepResult]) -> str:
        lines = []
        for ticker in tickers:
            gaps = self._gaps_of(ticker)
            left = [*(gap["line_item"] for gap in gaps["line_items"]), *gaps["breakdowns"]]
            collected = done.get(_key(ticker))
            if collected is None and not left:
                continue
            closed = [name for name in _claimed_closed(collected) if name not in left]
            lines.append(f"{ticker}: closed {_listed(closed)}; left {_listed(left)}")
        return "\n".join(lines) or "No gap to close."


def _key(ticker: str) -> str:
    return f"collect.{ticker}"


def _claimed_closed(collected: StepResult | None) -> list[str]:
    text = "" if collected is None else collected.text
    claims = (_CLOSED_LINE.match(line) for line in text.splitlines())
    return list(dict.fromkeys(claim[1] for claim in claims if claim and claim[1] in GAP_NAMES))


def _listed(names: Sequence[str]) -> str:
    return ", ".join(names) or "none"

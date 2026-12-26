from collections.abc import Mapping

from solidus.kernel.facade import ticker_symbol
from solidus.quarter_updates.ports.facade import CompanyNotLoaded
from solidus.quarter_updates.usecases.quarter_ports import QuarterPorts
from solidus.quarter_updates.usecases.selection import CALL_TRENDS_ITEM, JUDGMENT_PREFIX, Selectable, selectable


class QuarterUpdateService:
    def __init__(self, ports: QuarterPorts) -> None:
        self._ports = ports

    def preview_quarter_update(self, *, ticker: str) -> dict:
        ticker = ticker_symbol(ticker)
        research = self._ports.research(ticker)
        if research is None:
            raise CompanyNotLoaded(f"{ticker} is not loaded; load it with request_load first")
        found = selectable(research, self._ports.depth(ticker), self._ports.latest_quarter(ticker))
        items = {each["item"]: each for each in research["items"]}
        waiting_for_annual_report = found.annual_report_items
        return {
            "company": ticker,
            "offered": found.offered,
            "reason": found.reason,
            "quarter": found.quarter,
            "period_end": found.period_end,
            "sections": _sections(found, items),
            "judgments": [_judgment(target, items[f"{JUDGMENT_PREFIX}{target}"]) for target in found.judgments],
            "kpis_waiting": [{"name": name, "label": label} for name, label in self._ports.kpis_waiting(ticker)],
            "annual_report_items": waiting_for_annual_report,
            "annual_report_note": (
                f"{waiting_for_annual_report} items wait for a research run, because they are renewed by the "
                "annual report" if waiting_for_annual_report else None),
            "budget_usd": self._ports.budget_usd,
        }


def _sections(found: Selectable, items: Mapping[str, dict]) -> list[dict]:
    chosen = []
    if found.call_section is not None:
        chosen.append(f"section:{found.call_section}")
    if found.call_trends:
        chosen.append(CALL_TRENDS_ITEM)
    return [
        {"key": name.removeprefix("section:"), "title": items[name]["title"],
         "why": "new" if items[name]["state"] == "missing" else "needs renewal",
         "rests_on": items[name]["rests_on"], "selected": True}
        for name in chosen
    ]


def _judgment(target: str, item: dict) -> dict:
    return {"target": target, "title": item["title"], "rests_on": item["rests_on"], "selected": True}

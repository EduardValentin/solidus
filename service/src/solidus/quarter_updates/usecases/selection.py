from collections.abc import Mapping
from dataclasses import dataclass

RESEARCHED_DEPTHS = ("researched", "projected")
CALL_TRENDS_ITEM = "section:call_trends"
VERDICT_ITEM = "section:verdict"
JUDGMENT_PREFIX = "judgment:"


@dataclass(frozen=True)
class Selectable:
    offered: bool
    reason: str | None
    quarter: str | None
    period_end: str | None
    call_section: str | None
    call_trends: bool
    judgments: tuple[str, ...]
    annual_report_items: int


def selectable(research: Mapping[str, object], depth: str | None, latest_quarter: str | None) -> Selectable:
    """`research` is every item `read_research` lists for one company, with its `company` and `latest`."""
    company, latest, items = research["company"], research["latest"], research["items"]
    period_end = None if latest is None else latest["period_end"]
    waiting_for_annual_report = sum(
        each["renewed_by"] == "annual_report" and each["needs_renewal"] for each in items)

    def not_offered(reason: str, annual_report_items: int) -> Selectable:
        return Selectable(False, reason, latest_quarter, period_end, None, False, (), annual_report_items)

    # One judgment gives a company its depth, but leaves no research that a quarter could renew
    written = any(each["kind"] == "section" and each["item"] != VERDICT_ITEM and each["state"] != "missing"
                  for each in items)
    if depth not in RESEARCHED_DEPTHS or not written:
        return not_offered(f"{company} has no research yet; start a research run first", 0)
    call_key = None if latest_quarter is None else f"calls/{latest_quarter}"
    call_is_new = any(each["item"] == f"section:{call_key}" and each["state"] == "missing" for each in items)
    due = [each["item"] for each in items if each["renewed_by"] == "quarter" and each["needs_renewal"]]
    if not call_is_new and not due:
        return not_offered(f"{company}'s research already rests on {latest_quarter or period_end}",
                           waiting_for_annual_report)
    return Selectable(
        offered=True,
        reason=None,
        quarter=latest_quarter,
        period_end=period_end,
        call_section=call_key if call_is_new else None,
        call_trends=call_is_new or CALL_TRENDS_ITEM in due,
        judgments=tuple(item.removeprefix(JUDGMENT_PREFIX) for item in due if item.startswith(JUDGMENT_PREFIX)),
        annual_report_items=waiting_for_annual_report,
    )

import logging
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field

from research_data.aggregate.corrections import Corrections
from research_data.aggregate.claims import NOT_REPORTED
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import CheckResult, LineItemValue
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.errors import DatabaseBusy, SchemaMismatch
from research_data.usecases.context import ServiceContext
from research_data.usecases.derivation import (
    QUARTERS_SHOWN,
    CollectionFailed,
    DerivedCompany,
    Sources,
    derive_or_fail,
    write_derived,
)

logger = logging.getLogger(__name__)
GAP_STATUSES = ("mismatch", "unmapped")
STATUS_SEVERITY = ("mismatch", "unmapped", NOT_REPORTED, "computed", "resolved")


@dataclass(frozen=True)
class LineItemStatus:
    name: str
    status: str
    detail: str


@dataclass(frozen=True)
class Receipt:
    status: str
    company: dict | None
    periods: dict
    line_items: list[LineItemStatus]
    checks: list[CheckResult]
    sources: list[dict]
    reason: str | None
    checks_summary: dict[str, int] = field(default_factory=dict)
    skipped_filings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {**asdict(self), "checks": [_check_entry(check) for check in self.checks]}


def _check_entry(check: CheckResult) -> dict:
    return {"name": check.name, "fiscal_year": check.fiscal_year, "status": check.status, "detail": check.detail}


def collect_company(context: ServiceContext, *, subject: str, ticker: str) -> Receipt:
    sources = Sources(context.now)
    try:
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    except InvalidTicker as error:
        return _failed(sources, str(error))
    try:
        collection = derive_or_fail(context, subject, ticker, sources, Corrections())
        write_derived(context, subject, collection)
    except (CollectionFailed, SchemaMismatch, DatabaseBusy) as failure:
        return _failed(sources, str(failure))
    except Exception as error:
        logger.exception("storing %s failed", ticker)
        return _failed(sources, f"could not store the figures: {type(error).__name__}: {error}")
    return _receipt(collection, sources)


def _failed(sources: Sources, reason: str) -> Receipt:
    periods = {"annual": [], "quarterly": [], "latest_quarters": [], "latest_period_end": None}
    return Receipt("failed", None, periods, [], [], sources.used, reason)


def _line_item_statuses(annual_values: Sequence[LineItemValue]) -> list[LineItemStatus]:
    by_item: dict[str, list[LineItemValue]] = defaultdict(list)
    for value in annual_values:
        by_item[value.line_item].append(value)
    order = list(REGISTRY)
    statuses = []
    for name in sorted(by_item, key=order.index):
        worst = min((value.status for value in by_item[name]), key=STATUS_SEVERITY.index)
        years = sorted(value.fiscal_year for value in by_item[name] if value.status == worst)
        statuses.append(LineItemStatus(name, worst, _status_detail(worst, years)))
    return statuses


def _status_detail(status: str, years: Sequence[int]) -> str:
    listed = ", ".join(map(str, years))
    if status in GAP_STATUSES:
        return f"{status} in {listed}"
    if status == NOT_REPORTED:
        return f"not reported in {listed}"
    return ""


def _receipt(collection: DerivedCompany, sources: Sources) -> Receipt:
    company = collection.company
    annual_values = [v for v in collection.values if v.period_type == "FY"]
    quarter_labels = sorted({(v.fiscal_year, v.fiscal_quarter) for v in collection.values if v.period_type == "Q"})
    latest_year = collection.annual.fiscal_years[-1]
    line_items = _line_item_statuses(annual_values)
    checks = collection.checks
    has_gaps = (
        any(line.status in GAP_STATUSES for line in line_items)
        or any(check.status == "fail" for check in checks)
        or bool(collection.skipped)
    )
    quarterly = [f"FY{year}Q{quarter}" for year, quarter in quarter_labels]
    return Receipt(
        status="complete_with_gaps" if has_gaps else "complete",
        company={"ticker": company.ticker, "name": company.name, "sec_identifier": company.cik,
                 "fiscal_year_end": company.fiscal_year_end},
        periods={
            "annual": list(collection.annual.fiscal_years),
            "quarterly": quarterly,
            "latest_quarters": quarterly[-QUARTERS_SHOWN:],
            "latest_period_end": max(v.period_end for v in collection.values).isoformat(),
        },
        line_items=line_items,
        checks=[
            CheckResult(c.name, c.fiscal_year, c.status, c.summary)
            for c in checks if c.fiscal_year == latest_year or c.status == "fail"
        ],
        sources=sources.used,
        reason=None,
        checks_summary=dict(Counter(check.status for check in checks)),
        skipped_filings=list(collection.skipped),
    )

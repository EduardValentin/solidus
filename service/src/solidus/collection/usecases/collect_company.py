from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from functools import partial

from solidus.collection.usecases.chosen_breakdowns import candidate_breakdowns
from solidus.collection.usecases.company_rules import CompanyRules
from solidus.collection.usecases.corrections import Corrections
from solidus.figures.facade import NOT_REPORTED
from solidus.kernel.facade import Breakdown, CheckResult, InvalidTicker, LineItemValue, REGISTRY, ticker_symbol
from solidus.collection.ports.facade import DatabaseBusy
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.derivation import (
    CollectionFailed,
    derive_or_fail,
    DerivedCompany,
    QUARTERS_SHOWN,
    Sources,
    with_breakdowns,
    write_derived,
    WriteRefused,
)

GAP_STATUSES = ("mismatch", "unmapped")
STATUS_SEVERITY = ("mismatch", "unmapped", NOT_REPORTED, "not_disclosed", "computed", "resolved")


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
    chosen_breakdowns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {**asdict(self), "checks": [_check_entry(check) for check in self.checks]}


def _check_entry(check: CheckResult) -> dict:
    return {"name": check.name, "fiscal_year": check.fiscal_year, "status": check.status, "detail": check.detail}


def collect_company(context: ServiceContext, *, ticker: str) -> Receipt:
    sources = Sources(context.now)
    try:
        ticker = ticker_symbol(ticker)
    except InvalidTicker as error:
        return _failed(sources, str(error))
    try:
        derived = derive_or_fail(context, ticker, sources, Corrections())
        collection, chosen = _write_with_candidates(context, derived)
    except (CollectionFailed, DatabaseBusy) as failure:
        return _failed(sources, str(failure))
    except Exception as error:
        context.diagnostics.exception("storing %s failed", ticker)
        return _failed(sources, f"could not store the figures: {type(error).__name__}: {error}")
    return _receipt(collection, sources, chosen)


def _write_with_candidates(context: ServiceContext, derived: DerivedCompany) -> tuple[DerivedCompany, list[str]]:
    rules = CompanyRules.for_new_year(context, derived)
    trial = rules.apply_mappings(derived)
    local = rules.verified_breakdowns(trial)
    selected = {b.name for b in local}
    candidates = [*local, *(b for b in candidate_breakdowns(trial) if b.name not in selected)]
    if candidates:
        trial = with_breakdowns(trial, candidates)
    if not candidates and not trial.extra.mappings:
        return write_derived(context, derived), []
    try:
        stored = write_derived(context, trial, save=trial.extra,
                               refusal=partial(_reasons_to_refuse, candidates, bool(local or trial.extra.mappings)))
    except WriteRefused:
        return write_derived(context, derived), []
    return stored, [candidate.name for candidate in candidates]


def _reasons_to_refuse(candidates: Sequence[Breakdown], reused: bool, derived: DerivedCompany) -> list[str]:
    if reused:
        return ["the saved rules changed during collection"]
    saved = {b.name for b in derived.saved.company.breakdowns
             if len(b.members) > 1 and b.years.covers(derived.annual.fiscal_years[-1])}
    clashes = [f"a breakdown named {candidate.name} was saved while this collection ran"
               for candidate in candidates if candidate.name in saved]
    failures = [sentence for candidate in candidates
                for sentence in derived.breakdown_failures.get(candidate.name, {}).values()]
    return [*clashes, *failures]


def _failed(sources: Sources, reason: str) -> Receipt:
    periods = {"annual": [], "quarterly": [], "latest_quarters": [], "latest_period_end": None,
               "year_end_changes": []}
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
    if status == "not_disclosed":
        return f"not separately disclosed in {listed}"
    if status == NOT_REPORTED:
        return f"not reported in {listed}"
    return ""


def _receipt(collection: DerivedCompany, sources: Sources, chosen_breakdowns: Sequence[str] = ()) -> Receipt:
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
            "year_end_changes": [change.sentence for change in collection.annual.year_end_changes()],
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
        chosen_breakdowns=list(chosen_breakdowns),
    )

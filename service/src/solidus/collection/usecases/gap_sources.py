from collections import defaultdict
from contextlib import closing
from datetime import date

from solidus.collection.ports.facade import STATEMENT_TABLES, StoreReader
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.gap_documents import annual_reports, can_cite_report, FULL_REPORT, report_path
from solidus.collection.usecases.read import statement_rows, StatementOfYear
from solidus.figures.facade import AnnualReportSegments, matches_note
from solidus.kernel.facade import (
    concepts, LineItemValue, REGISTRY, ticker_symbol, UNRESOLVED_PROBLEMS,
)

PAGE_SIZE = 40


def read_gap_sources(context: ServiceContext, *, ticker: str, group: str, offset: int = 0) -> dict:
    ticker = ticker_symbol(ticker)
    if group not in (*STATEMENT_TABLES, "breakdowns") or offset < 0:
        raise ValueError("choose income, balance, cash_flow or breakdowns and a nonnegative offset")
    with closing(context.read_store()) as reader, reader.transaction():
        values = [v for v in reader.line_item_values(ticker) if v.period_type == "FY"]
        reports = annual_reports(reader, ticker)
        if group == "breakdowns":
            info, rows = _breakdowns(reader, ticker, values, reports)
        else:
            info, rows = _statement(reader, ticker, group, values, reports)
            if offset:
                info = {"columns": info["columns"]}
    end = offset + PAGE_SIZE
    return {**info, "rows": rows[offset:end], "next_offset": end if end < len(rows) else None}


def _statement(reader: StoreReader, ticker: str, group: str, values: list[LineItemValue],
               reports: dict[date, str]) -> tuple[dict, list[list]]:
    open_by_year = defaultdict(list)
    for value in values:
        if REGISTRY[value.line_item].statement == group and value.status in UNRESOLVED_PROBLEMS:
            open_by_year[value.fiscal_year].append(value)
    documents = {d.path for d in reader.documents(ticker) if d.kind == FULL_REPORT}
    found = defaultdict(list)
    paths, missing = {}, []
    for year, gaps in sorted(open_by_year.items(), reverse=True):
        annual = [v for v in values if v.fiscal_year == year]
        rows = statement_rows(reader, StatementOfYear(ticker, group, annual))
        if not rows:
            missing.append(year)
            continue
        for row in rows:
            if not row["assigned_to"]:
                found["statement", row["concept"], row["label"], row["unit"], row["is_total"]].append(year)
        end = gaps[0].period_end
        accession = reports.get(end)
        if not accession:
            continue
        if group == "balance":
            for row in reader.filed_rows(ticker, accession, "note"):
                if row.period.end == end and any(matches_note(REGISTRY[v.line_item], row) for v in gaps):
                    found["note", row.concept, row.label, row.unit, row.is_total].append(year)
        path = report_path(ticker, accession)
        if path in documents and any(can_cite_report(v) for v in gaps):
            paths[str(year)] = path
    candidates = [[*key, sorted(set(years), reverse=True)] for key, years in found.items()]
    return {"columns": ["source", "concept", "label", "unit", "is_total", "years"],
            "reports": paths, "missing_statement": missing}, candidates


def _breakdowns(reader: StoreReader, ticker: str, values: list[LineItemValue],
                reports: dict[date, str]) -> tuple[dict, list[dict]]:
    revenue = max((v for v in values if v.line_item == "revenue"), key=lambda v: v.fiscal_year, default=None)
    if not revenue or revenue.value is None or not revenue.expression or revenue.period_end not in reports:
        return {"unavailable": "latest annual revenue or its filing is missing"}, []
    report = AnnualReportSegments(
        revenue.fiscal_year, revenue.period_end, None, revenue.value, frozenset(concepts(revenue.expression)),
        reader.segments(ticker, reports[revenue.period_end]))
    if not report.has_filed_total(reader.filed_rows(ticker, reports[revenue.period_end], "income")):
        return {"unavailable": "latest annual revenue is missing from the filed income statement"}, []
    members = [{"concept": row.concept, "dimensions": row.dimensions, "value": row.value}
               for row in sorted(report.current_figures(), key=lambda row: (row.concept, row.dimensions, row.value))]
    return {"fiscal_year": report.fiscal_year, "revenue": report.total,
            "not_separately_disclosed": reader.no_breakdown_declarations(ticker)}, members

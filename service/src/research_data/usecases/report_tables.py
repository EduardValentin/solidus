import os
import tempfile
from contextlib import closing
from datetime import date
from pathlib import Path

from research_data.aggregate.tables.catalogue import ReportData, build_table
from research_data.aggregate.tables.company import CompanyData
from research_data.aggregate.tables.model import render
from research_data.aggregate.tables.placement import markers, with_tables
from research_data.domain.records import (
    BreakdownFigure, FiledRow, InsiderTransaction, MetricValue, Period,
)
from research_data.domain.tickers import ticker_symbol
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.context import ServiceContext
from research_data.usecases.read import STATEMENT_TABLES, annual_report_rows, line_item_value

VALUE_TABLES = (*STATEMENT_TABLES.values(), "quarters")


def read_table(context: ServiceContext, *, subject: str, table: str) -> dict:
    subject = ticker_symbol(subject)
    if not context.has_database(subject):
        raise ValueError(f"{subject} has not been collected")
    with closing(context.read_store(subject)) as store, store.transaction():
        data = report_data(store, subject)
    return {"table": table, "markdown": render(build_table(table, data))}


def report_path(context: ServiceContext, subject: str, report: str) -> Path:
    subject = ticker_symbol(subject)
    if Path(report).is_absolute():
        raise ValueError(f"report must be a path relative to the workspace, not {report}")
    if not report.endswith(".md"):
        raise ValueError(f"report must be a Markdown file ending in .md, not {report}")
    folder = (context.workspace / "tickers" / subject).resolve()
    path = (context.workspace / report).resolve()
    if not path.is_relative_to(folder):
        raise ValueError(f"report must lie under tickers/{subject}/, not {report}")
    if ".raw" in (part.casefold() for part in path.relative_to(folder).parts):
        raise ValueError(f"report must not lie under a .raw folder: {report}")
    if not path.is_file():
        raise ValueError(f"report does not exist: {report}")
    return path


def place_tables(context: ServiceContext, *, subject: str, report: str) -> dict:
    subject = ticker_symbol(subject)
    path = report_path(context, subject, report)
    if not context.has_database(subject):
        raise ValueError(f"{subject} has not been collected")
    with path.open(newline="", encoding="utf-8") as file:
        text = file.read()
    specs = list(dict.fromkeys(marker.spec for marker in markers(text)))
    built: dict[str, str] = {}
    problems: list[str] = []
    with closing(context.read_store(subject)) as store, store.transaction():
        data = report_data(store, subject)
    for spec in specs:
        try:
            built[spec] = render(build_table(spec, data))
        except ValueError as refusal:
            problems.append(str(refusal))
    placed_text = with_tables(text, built)
    changed = [spec for spec in built if _contents(text, spec) != _contents(placed_text, spec)]
    if placed_text != text:
        _replace(path, placed_text)
    return {"report": report, "placed": list(built), "changed": changed, "problems": problems}


def _contents(text: str, spec: str) -> list[str | None]:
    return [marker.content for marker in markers(text) if marker.spec == spec]


def _replace(path: Path, text: str) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w", newline="", encoding="utf-8") as file:
            file.write(text)
        os.chmod(temporary, path.stat().st_mode)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def report_data(store: SqliteStore, subject: str) -> ReportData:
    companies = store.rows("companies")
    subject_row = next(row for row in companies if row["role"] == "subject")
    peers = sorted((row for row in companies if row["role"] != "subject"), key=lambda row: row["ticker"])
    return ReportData(
        subject=_company(store, subject_row, labelled=True),
        peers=[_company(store, row, labelled=False) for row in peers],
        presented=_presented(store, subject_row["ticker"]),
        breakdown_figures=[_breakdown_figure(row) for row in store.rows("breakdown_figures", subject)],
        insider_transactions=[_insider_transaction(row) for row in store.rows("insider_transactions", subject)],
    )


def _company(store: SqliteStore, row: dict, *, labelled: bool) -> CompanyData:
    ticker = row["ticker"]
    return CompanyData(
        ticker, row["name"],
        [line_item_value(value) for table in VALUE_TABLES for value in store.rows(table, ticker)],
        [_metric_value(metric) for metric in store.rows("metrics", ticker)],
        _labels(store, ticker) if labelled else {},
    )


def _labels(store: SqliteStore, ticker: str) -> dict[str, str]:
    rows = sorted(store.rows("filed_statement", ticker), key=lambda row: row["fiscal_year"])
    return {row["concept"]: row["label"] for row in rows}


def _presented(store: SqliteStore, ticker: str) -> dict[str, list[FiledRow]]:
    presented: dict[str, list[FiledRow]] = {}
    for statement, table in STATEMENT_TABLES.items():
        annual_values = store.rows(table, ticker)
        if not annual_values:
            continue
        latest = max(row["fiscal_year"] for row in annual_values)
        latest_values = [row for row in annual_values if row["fiscal_year"] == latest]
        report = annual_report_rows(store, ticker, statement, latest, latest_values)
        if report:
            presented[statement] = [
                _filed_row(row) for row in store.rows("filed_statement", ticker, accession=report[0]["accession"],
                                                      statement=statement)]
    return presented


def _filed_row(row: dict) -> FiledRow:
    start = None if row["period_start"] is None else date.fromisoformat(row["period_start"])
    return FiledRow(row["statement"], row["position"], row["depth"], row["concept"], row["label"], row["is_total"],
                    Period(start, date.fromisoformat(row["period_end"])), row["value"], row["negated"], row["unit"])


def _metric_value(row: dict) -> MetricValue:
    return MetricValue(row["metric"], row["period_type"], row["fiscal_year"], row["fiscal_quarter"], row["value"],
                       tuple(filter(None, row["inputs"].split(","))),
                       tuple(filter(None, row["inputs_not_reported"].split(","))))


def _breakdown_figure(row: dict) -> BreakdownFigure:
    return BreakdownFigure(row["breakdown"], row["member"], row["position"], row["fiscal_year"],
                           date.fromisoformat(row["period_end"]), row["value"], row["share_pct"], row["growth_pct"])


def _insider_transaction(row: dict) -> InsiderTransaction:
    return InsiderTransaction(row["insider"], row["role"], date.fromisoformat(row["date"]), row["code"],
                              row["direction"], row["shares"], row["price"], row["open_market"], row["accession"],
                              row["form"])

from contextlib import closing
from datetime import date
from pathlib import PurePosixPath

from research_data.aggregate.citations import (
    AMBIGUOUS, UNMARKED, UNREADABLE, CitedFigure, cited_figures, supports,
)
from research_data.aggregate.tables.catalogue import QUARTER_TABLE, TABLE_NAMES, ReportData, build_table
from research_data.aggregate.tables.company import CompanyData
from research_data.aggregate.tables.model import BuiltTable, Figure, render
from research_data.aggregate.tables.placement import markers, outside_tables, with_tables
from research_data.domain.records import (
    BreakdownFigure, FiledRow, InsiderTransaction, MetricValue, Period,
)
from research_data.domain.tickers import ticker_symbol
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.context import SUBJECT_ROLE, ServiceContext
from research_data.usecases.read import STATEMENT_TABLES, VALUE_TABLES, annual_report_rows, line_item_value

NOT_PLACED = "the table is not placed"
OUT_OF_DATE = "the table is out of date"
UNSUPPORTED = "not in a built table and not recorded from text"
UNREADABLE_SCALE = "the figure's scale cannot be read"
AMBIGUOUS_SCALE = 'write the scale or "per share" with this figure'
UNIT_IN_HEADING = "write the unit with this figure; a unit in a table heading is not read"
IN_A_STALE_TABLE = ("the {spec} table in {report} would hold this figure but is out of date; "
                    "run place_tables on that report")
PROBLEMS = {UNREADABLE: UNREADABLE_SCALE, AMBIGUOUS: AMBIGUOUS_SCALE, UNMARKED: UNIT_IN_HEADING}


def read_table(context: ServiceContext, *, subject: str, table: str) -> dict:
    subject = ticker_symbol(subject)
    if not context.has_collected(subject):
        raise ValueError(f"{subject} has not been collected")
    with closing(context.read_store(subject)) as store, store.transaction():
        data = report_data(store, subject)
    return {"table": table, "markdown": render(build_table(table, data))}


def under_raw(relative: PurePosixPath) -> bool:
    return ".raw" in (part.casefold() for part in relative.parts)


def report_path(context: ServiceContext, subject: str, report: str) -> str:
    subject = ticker_symbol(subject)
    if PurePosixPath(report).is_absolute():
        raise ValueError(f"report must be a path relative to the workspace, not {report}")
    if not report.endswith(".md"):
        raise ValueError(f"report must be a Markdown file ending in .md, not {report}")
    folder = context.files.resolved(f"tickers/{subject}")
    path = context.files.resolved(report)
    if folder is None or path is None or not PurePosixPath(path).is_relative_to(folder):
        raise ValueError(f"report must lie under tickers/{subject}/, not {report}")
    if under_raw(PurePosixPath(path).relative_to(folder)):
        raise ValueError(f"report must not lie under a .raw folder: {report}")
    if context.files.size(path) is None:
        raise ValueError(f"report does not exist: {report}")
    return path


def place_tables(context: ServiceContext, *, subject: str, report: str) -> dict:
    subject = ticker_symbol(subject)
    path = report_path(context, subject, report)
    if not context.has_collected(subject):
        raise ValueError(f"{subject} has not been collected")
    text = _read_report(context, path, report)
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
        context.files.save(path, placed_text)
    return {"report": report, "placed": list(built), "changed": changed, "problems": problems}


def check_report(context: ServiceContext, *, subject: str, report: str) -> dict:
    subject = ticker_symbol(subject)
    path = report_path(context, subject, report)
    if not context.has_collected(subject):
        raise ValueError(f"{subject} has not been collected")
    text = _read_report(context, path, report)
    reports = {report: text, **_other_reports(context, subject, path)}
    with closing(context.read_store(subject)) as store, store.transaction():
        data = report_data(store, subject)
        recorded = [Figure(row["value"], row["unit"]) for row in store.rows("text_figures")]
    built, refusals = _built_tables({marker.spec for each in reports.values() for marker in markers(each)}, data)
    rendered = {spec: render(table) for spec, table in built.items()}
    current = {spec for each in reports.values() for spec in _current_tables(each, rendered)}
    figures = [*recorded, *(figure for spec in current for figure in built[spec].figures)]
    stale = {(name, spec): built[spec].figures for name, each in reports.items()
             for spec in sorted(_placed_tables(each, rendered) - current)}
    findings = sorted([*_marker_findings(text, built, refusals), *_unsupported_figures(text, figures, stale)],
                      key=lambda finding: finding["line"])
    return {"report": report, "status": "fail" if findings else "pass", "findings": findings}


def _read_report(context: ServiceContext, path: str, name: str) -> str:
    try:
        return context.files.read(path).decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{name} is not UTF-8 text") from None
    except OSError as error:
        raise ValueError(f"{name} cannot be read: {error.strerror or error}") from None


def _other_reports(context: ServiceContext, subject: str, report: str) -> dict[str, str]:
    folder = context.files.resolved(f"tickers/{subject}")
    try:
        found = context.files.files_under(f"tickers/{subject}", ".md")
    except OSError as error:
        raise ValueError(f"tickers/{subject}/ cannot be searched: {error.strerror or error}") from None
    paths = sorted({path for path in map(context.files.resolved, found) if path is not None})
    names = {path: f"tickers/{subject}/{PurePosixPath(path).relative_to(folder).as_posix()}" for path in paths
             if folder is not None and path != report and PurePosixPath(path).is_relative_to(folder)
             and not under_raw(PurePosixPath(path).relative_to(folder))}
    return {name: _read_report(context, path, name) for path, name in names.items()}


def _built_tables(specs: set[str], data: ReportData) -> tuple[dict[str, BuiltTable], dict[str, str]]:
    built: dict[str, BuiltTable] = {}
    refusals: dict[str, str] = {}
    for spec in specs:
        try:
            built[spec] = build_table(spec, data)
        except ValueError as refusal:
            refusals[spec] = str(refusal)
    return built, refusals


def _placed_tables(text: str, rendered: dict[str, str]) -> set[str]:
    return {marker.spec for marker in markers(text) if marker.content is not None and marker.spec in rendered}


def _current_tables(text: str, rendered: dict[str, str]) -> set[str]:
    fresh = markers(with_tables(text, rendered))
    return {marker.spec for position, marker in enumerate(markers(text))
            if marker.content is not None and marker.spec in rendered and position < len(fresh)
            and fresh[position].spec == marker.spec and fresh[position].content == marker.content}


def _marker_findings(text: str, built: dict[str, BuiltTable], refusals: dict[str, str]) -> list[dict]:
    fresh = markers(with_tables(text, {spec: render(table) for spec, table in built.items()}))
    findings = []
    for position, marker in enumerate(markers(text)):
        placed = fresh[position] if position < len(fresh) else None
        if marker.content is None:
            problem = NOT_PLACED
        elif marker.spec in refusals:
            problem = refusals[marker.spec]
        elif placed is None or placed.spec != marker.spec or placed.content != marker.content:
            problem = OUT_OF_DATE
        else:
            continue
        findings.append({"line": marker.line, "text": marker.spec, "problem": problem})
    return findings


def _unsupported_figures(text: str, figures: list[Figure],
                         stale: dict[tuple[str, str], list[Figure]]) -> list[dict]:
    return [{"line": cited.line, "text": cited.text, "problem": _problem(cited, stale)}
            for cited in cited_figures(outside_tables(text))
            if not any(supports(figure, cited) for figure in figures)]


def _problem(cited: CitedFigure, stale: dict[tuple[str, str], list[Figure]]) -> str:
    if cited.kind in PROBLEMS:
        return PROBLEMS[cited.kind]
    holding = next((placement for placement, figures in stale.items()
                    if any(supports(figure, cited) for figure in figures)), None)
    if holding is None:
        return UNSUPPORTED
    report, spec = holding
    return IN_A_STALE_TABLE.format(spec=spec, report=report)


def _contents(text: str, spec: str) -> list[str | None]:
    return [marker.content for marker in markers(text) if marker.spec == spec]


def report_data(store: SqliteStore, subject: str) -> ReportData:
    companies = store.rows("companies")
    subject_row = next((row for row in companies if row["role"] == SUBJECT_ROLE), None)
    if subject_row is None:
        raise ValueError(f"{subject} has not been collected")
    peers = sorted((row for row in companies if row["role"] != SUBJECT_ROLE), key=lambda row: row["ticker"])
    return ReportData(
        subject=_company(store, subject_row, labelled=True),
        peers=[_company(store, row, labelled=False) for row in peers],
        presented=_presented(store, subject_row["ticker"]),
        breakdown_figures=[_breakdown_figure(row) for row in store.rows("breakdown_figures", subject)],
        stored_breakdowns=frozenset(row["name"] for row in store.rows("breakdowns", subject)),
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

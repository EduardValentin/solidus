import json
from contextlib import closing
from pathlib import PurePosixPath

from research_data.usecases.errors import SchemaMismatch
from research_data.usecases.context import SUBJECT_ROLE, ServiceContext
from research_data.usecases.report_tables import under_raw

SCHEMA_VERSION = 2
COLUMNS = ("Ticker", "Company", "Latest period", "Collected", "Peers", "Reports")
GENERATED_NOTE = "This file is generated from the ticker databases and must not be edited by hand."
NOTHING_RESEARCHED = "No company has been researched yet."
EMPTY_CELL = "—"


class _NoSubject(Exception):
    pass


def update_index(context: ServiceContext) -> dict:
    entries: dict[str, dict] = {}
    skipped: list[str] = []
    for ticker in context.storage.subjects():
        try:
            if context.has_database(ticker):
                entries[ticker] = _entry(context, ticker)
        except (SchemaMismatch, _NoSubject):
            skipped.append(ticker)
    contents = {
        "tickers.json": json.dumps({"schema_version": SCHEMA_VERSION, "tickers": entries}, indent=2) + "\n",
        "INDEX.md": _index_markdown(entries),
    }
    written = [name for name, text in contents.items() if _write_if_changed(context, name, text)]
    return {"tickers": list(entries), "written": written, "skipped": skipped}


def _entry(context: ServiceContext, ticker: str) -> dict:
    with closing(context.read_store(ticker)) as store, store.transaction():
        companies = store.companies()
        subject = next((each for each in companies if each.role == SUBJECT_ROLE), None)
        if subject is None:
            raise _NoSubject(ticker)
        periods = [value.period_end for value in store.line_item_values(subject.company.ticker)]
    latest_period_end = max(periods, default=None)
    return {
        "company": subject.company.name,
        "sec_identifier": subject.company.cik,
        "latest_period_end": None if latest_period_end is None else latest_period_end.isoformat(),
        "collected": subject.collected_at.date().isoformat(),
        "peers": sorted(each.company.ticker for each in companies if each.role != SUBJECT_ROLE),
        "reports": _reports(context, ticker),
    }


def _reports(context: ServiceContext, ticker: str) -> list[str]:
    folder = PurePosixPath("tickers", ticker)
    relatives = (PurePosixPath(path).relative_to(folder) for path in context.files.files_under(str(folder), ".md"))
    return sorted(relative.as_posix() for relative in relatives if not under_raw(relative))


def _index_markdown(entries: dict[str, dict]) -> str:
    lines = ["# Research index", "", GENERATED_NOTE, ""]
    if not entries:
        lines.append(NOTHING_RESEARCHED)
    else:
        lines += [f"| {' | '.join(COLUMNS)} |", f"|{'---|' * len(COLUMNS)}"]
        lines += [_row(ticker, entry) for ticker, entry in entries.items()]
    return "\n".join(lines) + "\n"


def _row(ticker: str, entry: dict) -> str:
    cells = [f"[{ticker}](tickers/{ticker}/)", entry["company"].replace("|", "\\|"),
             entry["latest_period_end"] or EMPTY_CELL, entry["collected"],
             ", ".join(entry["peers"]) or EMPTY_CELL, ", ".join(entry["reports"]) or EMPTY_CELL]
    return f"| {' | '.join(cells)} |"


def _write_if_changed(context: ServiceContext, path: str, text: str) -> bool:
    if context.files.size(path) is not None and context.files.read(path).decode("utf-8") == text:
        return False
    context.files.save(path, text)
    return True

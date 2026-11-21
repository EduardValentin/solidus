import json
import os
import tempfile
from contextlib import closing
from pathlib import Path

from research_data.domain.tickers import ticker_symbol
from research_data.store.sqlite_store import SchemaMismatch
from research_data.usecases.context import ServiceContext
from research_data.usecases.read import STATEMENT_TABLES
from research_data.usecases.report_tables import under_raw

SCHEMA_VERSION = 2
INDEX_FILE_MODE = 0o644
PERIOD_TABLES = (*STATEMENT_TABLES.values(), "quarters")
COLUMNS = ("Ticker", "Company", "Latest period", "Collected", "Peers", "Reports")
GENERATED_NOTE = "This file is generated from the ticker databases and must not be edited by hand."
NOTHING_RESEARCHED = "No company has been researched yet."
EMPTY_CELL = "—"


class _NoSubject(Exception):
    pass


def update_index(context: ServiceContext) -> dict:
    entries: dict[str, dict] = {}
    skipped: list[str] = []
    for ticker in _folder_tickers(context):
        try:
            if context.has_database(ticker):
                entries[ticker] = _entry(context, ticker)
        except (SchemaMismatch, _NoSubject):
            skipped.append(ticker)
    contents = {
        "tickers.json": json.dumps({"schema_version": SCHEMA_VERSION, "tickers": entries}, indent=2) + "\n",
        "INDEX.md": _index_markdown(entries),
    }
    written = [name for name, text in contents.items() if _write_if_changed(context.workspace / name, text)]
    return {"tickers": list(entries), "written": written, "skipped": skipped}


def _folder_tickers(context: ServiceContext) -> list[str]:
    root = context.workspace / "tickers"
    if not root.is_dir():
        return []
    return sorted(folder.name for folder in root.iterdir() if folder.is_dir() and _is_ticker(folder.name))


def _is_ticker(name: str) -> bool:
    try:
        return ticker_symbol(name) == name
    except ValueError:
        return False


def _entry(context: ServiceContext, ticker: str) -> dict:
    with closing(context.read_store(ticker)) as store, store.transaction():
        companies = store.rows("companies")
        subject = next((row for row in companies if row["role"] == "subject"), None)
        if subject is None:
            raise _NoSubject(ticker)
        periods = [row["period_end"] for table in PERIOD_TABLES for row in store.rows(table, subject["ticker"])]
    return {
        "company": subject["name"],
        "sec_identifier": subject["cik"],
        "latest_period_end": max(periods, default=None),
        "collected": subject["collected_at"][:10],
        "peers": sorted(row["ticker"] for row in companies if row["role"] != "subject"),
        "reports": _reports(context.workspace / "tickers" / ticker),
    }


def _reports(folder: Path) -> list[str]:
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*.md")
                  if path.is_file() and not under_raw(path.relative_to(folder)))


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


def _write_if_changed(path: Path, text: str) -> bool:
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w", newline="", encoding="utf-8") as file:
            file.write(text)
        os.chmod(temporary, INDEX_FILE_MODE)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise
    return True

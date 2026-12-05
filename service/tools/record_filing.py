"""Record one annual report from the live SEC as a test fixture.

usage: record_filing.py <cik> <accession> <out_dir>
Saves the ticker list, submissions and company facts at the top of out_dir and the filing's
index.json and structured data files under out_dir/<accession>/, in the layout tests/fakes.py reads.
"""

import gzip
import json
import sys
import tempfile
from pathlib import Path

from solidus.figures.filed_statements import build_filed_statements
from solidus.app.config import sec_user_agent
from solidus.sources.sec.fetch.cache import RawCache
from solidus.sources.sec.fetch.http import SecHttp
from solidus.sources.sec.fetch.source import HttpSecSource
from solidus.sources.sec.parse.filing_index import FilingFiles, locate_files, parse_summary
from solidus.sources.sec.parse.xbrl_instance import parse_instance
from solidus.sources.sec.parse.xbrl_linkbases import (
    parse_calculation,
    parse_label_roles,
    parse_labels,
    parse_presentation,
)


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=1) + "\n")


def _write_gzip(path: Path, body: bytes) -> None:
    path.with_name(f"{path.name}.gz").write_bytes(gzip.compress(body, mtime=0))


def _statement_concepts(files: dict[str, bytes], names: FilingFiles) -> set[str]:
    filed = build_filed_statements(
        statements=parse_summary(files[names.summary]),
        presentation=parse_presentation(
            files[names.presentation], parse_labels(files[names.labels]), parse_label_roles(files[names.labels])),
        calculation=parse_calculation(files[names.calculation]) if names.calculation else [],
        facts=parse_instance(files[names.instance]),
    )
    return {row.concept for rows in filed.rows.values() for row in rows}


def _trimmed_facts(payload: dict, keep: set[str]) -> dict:
    facts = {
        taxonomy: {
            name: body for name, body in concepts.items()
            if taxonomy == "dei" or f"{taxonomy}:{name}" in keep
        }
        for taxonomy, concepts in payload["facts"].items()
    }
    return {**payload, "facts": {taxonomy: concepts for taxonomy, concepts in facts.items() if concepts}}


def _trimmed_submissions(payload: dict, accession: str) -> dict:
    recent = payload["filings"]["recent"]
    row = recent["accessionNumber"].index(accession)
    return {**payload, "filings": {"recent": {column: [values[row]] for column, values in recent.items()},
                                   "files": []}}


def _ticker_entry(tickers: dict, cik: str) -> dict:
    entry = next(e for e in tickers.values() if int(e["cik_str"]) == int(cik))
    return {"0": entry}


def record(cik: str, accession: str, out_dir: Path) -> None:
    with tempfile.TemporaryDirectory() as cache_dir:
        sec = HttpSecSource(SecHttp(sec_user_agent(), RawCache(Path(cache_dir))))
        index = sec.filing_index(cik, accession)
        names = locate_files(index)
        wanted = [names.instance, names.presentation, names.calculation, names.labels, names.summary]
        files = {name: sec.filing_file(cik, accession, name) for name in wanted if name}
        tickers = sec.company_tickers()
        submissions = sec.submissions(cik)
        facts = sec.company_facts(cik)

    filing_dir = out_dir / accession
    filing_dir.mkdir(parents=True, exist_ok=True)
    _write_json(filing_dir / "index.json", index)
    for name, body in files.items():
        _write_gzip(filing_dir / name, body)
    _write_json(out_dir / "company_tickers.json", _ticker_entry(tickers, cik))
    _write_json(out_dir / "submissions.json", _trimmed_submissions(submissions, accession))
    _write_gzip(out_dir / "company_facts.json",
                json.dumps(_trimmed_facts(facts, _statement_concepts(files, names))).encode())


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("usage: record_filing.py <cik> <accession> <out_dir>", file=sys.stderr)
        sys.exit(2)
    record(sys.argv[1], sys.argv[2], Path(sys.argv[3]))

import json
import shutil
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures"
MINI_ACCESSION = "0000000000-26-000001"


def mini_sec_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "sec"
    shutil.copytree(FIXTURES / "sec" / "mini", folder)
    shutil.copytree(FIXTURES / "xbrl" / "mini", folder / MINI_ACCESSION, dirs_exist_ok=True)
    return folder


def also_filed_by_region(mini_sec):
    path = mini_sec / MINI_ACCESSION / "mini-20251231_htm.xml"
    lines = path.read_text().splitlines(keepends=True)
    path.write_text("".join(
        line + (line.replace("d-2025-", "d-2025-region-").replace(
            "us-gaap:StatementBusinessSegmentsAxis", "srt:StatementGeographicalAxis") if "d-2025-" in line else "")
        for line in lines))


def add_annual_report_for_2026(mini_sec, accession="0000000000-27-000001"):
    shutil.copytree(mini_sec / MINI_ACCESSION, mini_sec / accession)
    path = mini_sec / "company_facts.json"
    payload = json.loads(path.read_text())
    for concepts in payload["facts"].values():
        for body in concepts.values():
            for entries in body["units"].values():
                entries.extend(
                    {**entry, **{key: entry[key].replace("2025", "2026") for key in ("start", "end") if key in entry},
                     "accn": accession, "fy": 2026, "filed": "2027-02-15"}
                    for entry in list(entries) if entry["end"].startswith("2025")
                )
    path.write_text(json.dumps(payload))
    folder = mini_sec / accession
    instance = folder / "mini-20251231_htm.xml"
    lines = instance.read_text().splitlines(keepends=True)
    instance.write_text("".join(
        line.replace("2025-", "2026-") for line in lines if 'contextRef="d-2024"' not in line
        and 'contextRef="i-2024"' not in line))
    return folder

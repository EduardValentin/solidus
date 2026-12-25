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

import shutil
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures"
MINI_ACCESSION = "0000000000-26-000001"


def mini_sec_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "sec"
    shutil.copytree(FIXTURES / "sec" / "mini", folder)
    shutil.copytree(FIXTURES / "xbrl" / "mini", folder / MINI_ACCESSION, dirs_exist_ok=True)
    return folder

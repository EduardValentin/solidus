import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fakes import FakePriceSource, FakeSecSource
from research_data.usecases.context import ServiceContext

FIXTURES = Path(__file__).parent.parent.parent / "fixtures"
MINI_ACCESSION = "0000000000-26-000001"
COLLECTED_AT = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)


def _context(tmp_path: Path, sec_fixtures: Path, years: int) -> ServiceContext:
    return ServiceContext(tmp_path / "workspace", FakeSecSource(sec_fixtures), FakePriceSource(), years,
                          lambda: COLLECTED_AT)


@pytest.fixture
def mini_sec(tmp_path) -> Path:
    folder = tmp_path / "sec"
    shutil.copytree(FIXTURES / "sec" / "mini", folder)
    shutil.copytree(FIXTURES / "xbrl" / "mini", folder / MINI_ACCESSION)
    return folder


@pytest.fixture
def context_mini(tmp_path, mini_sec) -> ServiceContext:
    return _context(tmp_path, mini_sec, years=10)


@pytest.fixture
def context_nike(tmp_path) -> ServiceContext:
    return _context(tmp_path, FIXTURES / "sec" / "nke-fy2026", years=1)

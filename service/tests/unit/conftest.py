from pathlib import Path

import pytest

from research_data.parse.xbrl_linkbases import parse_labels

MINI = Path(__file__).parent.parent / "fixtures" / "xbrl" / "mini"


def _mini_bytes(name: str) -> bytes:
    return (MINI / name).read_bytes()


@pytest.fixture
def mini_instance() -> bytes:
    return _mini_bytes("mini-20251231_htm.xml")


@pytest.fixture
def mini_pre() -> bytes:
    return _mini_bytes("mini-20251231_pre.xml")


@pytest.fixture
def mini_cal() -> bytes:
    return _mini_bytes("mini-20251231_cal.xml")


@pytest.fixture
def mini_summary() -> bytes:
    return _mini_bytes("FilingSummary.xml")


@pytest.fixture
def mini_labels() -> dict[str, str]:
    return parse_labels(_mini_bytes("mini-20251231_lab.xml"))

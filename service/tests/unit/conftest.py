from pathlib import Path

import pytest

from research_data.aggregate.filed_statements import FiledStatements, build_filed_statements
from research_data.domain.records import InstanceFact
from research_data.parse.filing_index import parse_summary
from research_data.parse.xbrl_instance import parse_instance
from research_data.parse.xbrl_linkbases import parse_calculation, parse_label_roles, parse_labels, parse_presentation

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
def mini_lab() -> bytes:
    return _mini_bytes("mini-20251231_lab.xml")


@pytest.fixture
def mini_labels(mini_lab) -> dict[str, str]:
    return parse_labels(mini_lab)


@pytest.fixture
def mini_facts(mini_instance) -> list[InstanceFact]:
    return parse_instance(mini_instance)


@pytest.fixture
def mini_inputs(mini_summary, mini_pre, mini_cal, mini_lab, mini_labels, mini_facts) -> dict:
    return {
        "statements": parse_summary(mini_summary),
        "presentation": parse_presentation(mini_pre, mini_labels, parse_label_roles(mini_lab)),
        "calculation": parse_calculation(mini_cal),
        "facts": mini_facts,
    }


@pytest.fixture
def mini(mini_inputs) -> FiledStatements:
    return build_filed_statements(**mini_inputs)

import pytest

from solidus.collection.ports import vocabulary
from solidus.figures import claims, not_reported
from solidus.figures.breakdowns import BREAKDOWN_NAMES
from solidus.figures.projections import ASSUMPTION_NAMES
from solidus.reports.tables import catalogue


@pytest.mark.parametrize("name, owner", [
    ("ASSUMPTION_NAMES", ASSUMPTION_NAMES),
    ("BREAKDOWN_NAMES", BREAKDOWN_NAMES),
    ("COVER_STATEMENT", claims.COVER_STATEMENT),
    ("DECLARABLE_STATEMENTS", not_reported.DECLARABLE_STATEMENTS),
    ("PROJECTION_CASE_TABLE", catalogue.PROJECTION_CASE_TABLE),
    ("QUARTER_TABLE", catalogue.QUARTER_TABLE),
    ("TABLE_NAMES", catalogue.TABLE_NAMES),
])
def test_a_name_the_operations_accept_equals_the_one_its_owning_component_uses(name, owner):
    assert getattr(vocabulary, name) == owner

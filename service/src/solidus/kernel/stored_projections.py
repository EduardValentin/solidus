from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime

from solidus.kernel.projection_trees import CaseValues, ProjectionTree, TreeProjection


@dataclass(frozen=True)
class StoredProjection:
    tree: ProjectionTree
    values: Mapping[str, CaseValues]
    base_year: Mapping[str, float]
    results: Mapping[str, TreeProjection]
    price: float | None
    price_as_of: date | None
    changed_at: datetime
    settled_at: datetime | None
    lens: str | None
    rationale: str | None
    basis: Mapping[str, str]

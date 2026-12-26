from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class VerdictInputs:
    state: str
    lens: str | None
    settled_at: datetime | None
    changed_at: datetime
    returns: Mapping[str, float | None]


def projection_refusals(company: str, inputs: VerdictInputs | None) -> list[str]:
    """Why a verdict cannot rest on the company's projection; empty when it can."""
    if inputs is None:
        return [f"{company} has no projection; propose and settle one first"]
    if inputs.state == "settled":
        return []
    if inputs.state == "changed_since_settled" and inputs.settled_at is not None:
        day = inputs.settled_at.astimezone(UTC).date().isoformat()
        return [f"{company}'s projection was changed after it was settled on {day}; settle it again first"]
    return [f"{company}'s projection is not settled; settle it with the company's assistant first"]

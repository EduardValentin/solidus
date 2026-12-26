from datetime import UTC, datetime

from solidus.kernel.facade import VerdictInputs

SETTLED_AT = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
SETTLED_PROJECTION = VerdictInputs(
    "settled", "compounder", SETTLED_AT, SETTLED_AT, {"bull": 14.0, "base": 9.5, "bear": -2.0})


class FakeVerdictInputs:
    def __init__(self, **by_company: VerdictInputs) -> None:
        self.by_company = by_company

    def inputs(self, company: str) -> VerdictInputs | None:
        return self.by_company.get(company)

from solidus.collection.usecases.derivation import DerivedCompany
from solidus.figures.facade import breakdown_candidate
from solidus.kernel.facade import Breakdown, BREAKDOWN_NAMES


def candidate_breakdowns(derived: DerivedCompany) -> list[Breakdown]:
    saved = {breakdown.name for breakdown in derived.saved.breakdowns}
    reports = derived.segment_reports("revenue")
    years = derived.annual.fiscal_years
    candidates = (breakdown_candidate(name, reports, years, derived.saved.breakdown_examples)
                  for name in BREAKDOWN_NAMES if name not in saved)
    return [candidate for candidate in candidates if candidate is not None]

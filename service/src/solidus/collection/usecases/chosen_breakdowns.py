from dataclasses import replace

from solidus.collection.usecases.derivation import DerivedCompany
from solidus.figures.facade import breakdown_candidate
from solidus.kernel.facade import Breakdown, BREAKDOWN_NAMES, scope_breakdown


def candidate_breakdowns(derived: DerivedCompany) -> list[Breakdown]:
    reports = derived.segment_reports("revenue")
    years = derived.annual.fiscal_years
    if not reports or max(r.fiscal_year for r in reports) != years[-1]:
        return []
    saved = {b.name for b in derived.saved.company.breakdowns if b.years.covers(years[-1]) and len(b.members) > 1}
    candidates = (breakdown_candidate(name, reports, years, derived.saved.shared.breakdowns)
                  for name in BREAKDOWN_NAMES if name not in saved)
    chosen = []
    for candidate in candidates:
        if candidate is None:
            continue
        earlier = [b.fiscal_year_to for b in derived.saved.company.breakdowns
                   if b.name == candidate.name and b.fiscal_year_to is not None and b.fiscal_year_to < years[-1]]
        if earlier and candidate.fiscal_year_from <= max(earlier):
            candidate = replace(candidate, fiscal_year_from=max(earlier) + 1)
        chosen.append(scope_breakdown(candidate, company_only=False))
    return chosen

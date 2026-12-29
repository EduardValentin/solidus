from contextlib import closing
from dataclasses import dataclass, replace

from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.derivation import DerivedCompany, FOUND_STATUSES, with_mappings
from solidus.collection.usecases.mappings import mapping_refusals
from solidus.figures.facade import AnnualReportSegments, apply_breakdowns
from solidus.kernel.facade import Breakdown, LineItemMapping


@dataclass(frozen=True)
class CompanyRules:
    mappings: tuple[LineItemMapping, ...] = ()
    breakdowns: tuple[Breakdown, ...] = ()

    @classmethod
    def for_new_year(cls, context: ServiceContext, derived: DerivedCompany) -> "CompanyRules":
        year = derived.annual.fiscal_years[-1]
        prior = derived.annual.year_before(year)
        if prior is None or year not in derived.filed_by_year:
            return cls()
        mappings = [m for m in derived.saved.company.mappings if m.fiscal_year_to == prior]
        splits = [b for b in derived.saved.company.breakdowns if b.fiscal_year_to == prior and len(b.members) >= 2]
        if not mappings and not splits:
            return cls()

        ticker = derived.company.ticker
        with closing(context.read_store()) as reader, reader.transaction():
            accession = derived.annual.annual_report_accessions()[year]
            if reader.filed_rows(ticker, accession, "income"):
                return cls()
            confirmed = {(v.line_item, v.expression) for v in reader.line_item_values(ticker, prior)
                         if v.period_type == "FY" and v.status in FOUND_STATUSES}
            reported = {f.breakdown for f in reader.breakdown_figures(ticker) if f.fiscal_year == prior}
        confirmed &= {(v.line_item, v.expression) for v in derived.values
                      if v.period_type == "FY" and v.fiscal_year == prior and v.status in FOUND_STATUSES}
        gaps = {v.line_item for v in derived.values if v.period_type == "FY" and v.fiscal_year == year
                and v.status == "unmapped" and not v.expression}
        gaps -= {m.line_item for m in derived.saved.company.mappings if m.years.covers(year)}
        gaps -= {d.line_item for d in derived.saved.company.declarations if d.covers(year)}
        reported -= {b.name for b in derived.saved.company.breakdowns if b.years.covers(year)}
        return cls(
            tuple(m.for_new_year(year) for m in mappings
                  if m.line_item in gaps and (m.line_item, m.expression) in confirmed),
            tuple(replace(b, fiscal_year_from=year, fiscal_year_to=year, company_only=True) for b in splits if b.name in reported),
        )

    def apply_mappings(self, derived: DerivedCompany) -> DerivedCompany:
        candidates = self.mappings
        while candidates:
            trial = with_mappings(derived, candidates)
            valid = tuple(m for m in candidates if not mapping_refusals(m, trial))
            if valid == candidates:
                return trial
            candidates = valid
        return derived

    def verified_breakdowns(self, derived: DerivedCompany) -> list[Breakdown]:
        if not self.breakdowns:
            return []
        year = derived.annual.fiscal_years[-1]
        reports = {r.fiscal_year: r for r in derived.segment_reports("revenue")}
        current = reports.get(year)
        prior = reports.get(derived.annual.year_before(year))
        if not current or not prior:
            return []
        return [b for b in self.breakdowns if _same_members(b, prior, current)
                and not apply_breakdowns([b], {"revenue": [current]}).failures]


def _same_members(split: Breakdown, prior: AnnualReportSegments, current: AnnualReportSegments) -> bool:
    def dimensions(report: AnnualReportSegments, tags: tuple[str, ...]) -> list[tuple]:
        return [f.dimensions for f in report.current_figures()
                if sorted(tag for _, tag, _ in f.dimensions) == sorted(tags)]

    for member in split.members:
        previous = dimensions(prior, member.tags)
        if len(previous) != 1 or previous != dimensions(current, member.tags):
            return False
    return True

import type {
  CaseName,
  Projection,
  ProjectionCase,
  ProjectionList,
  ProjectionTracking,
  Verdict,
} from '../../api/projections.ts'

const YEARS = [2027, 2028, 2029, 2030, 2031]

const node = (name: string, label: string, unit: string, changes: Partial<Projection['nodes'][number]> = {}) => ({
  name,
  label,
  unit,
  kind: 'assumption' as const,
  formula: null,
  inputs: [],
  better: 'higher',
  reported: null,
  base_value: null,
  basis: null,
  ...changes,
})

const computed = (formula: string, inputs: string[]) => ({ kind: 'computed' as const, formula, inputs })

/** A valued case whose figures grow from the given first-year revenue, so that two cases never read the same. */
export function valuedCase(name: CaseName, revenue = 48_000_000_000): ProjectionCase {
  return {
    case: name,
    valued: true,
    values: { growth: [3, 3, 3, 2, 2], gross_margin: [43, 43.5, 44, 44.5, 45] },
    years: YEARS.map((fiscal_year, index) => ({
      fiscal_year,
      figures: {
        gross_profit: revenue * 0.43 + index * 1_000_000_000,
        revenue: revenue + index * 1_000_000_000,
        growth: [3, 3, 3, 2, 2][index],
        gross_margin: [43, 43.5, 44, 44.5, 45][index],
        eps: 2 + index / 10,
      },
    })),
    share_price: 100,
    yearly_return_pct: 8.4,
    dividends_per_share_total: 5,
  }
}

export function unvaluedCase(name: CaseName): ProjectionCase {
  return {
    case: name,
    valued: false,
    values: {},
    years: [],
    share_price: null,
    yearly_return_pct: null,
    dividends_per_share_total: null,
  }
}

export function projection(changes: Partial<Projection> = {}): Projection {
  return {
    company: 'NKE',
    base_fiscal_year: 2026,
    fiscal_years: YEARS,
    state: 'proposed',
    settled_at: null,
    changed_at: '2026-12-20T12:00:00+00:00',
    price: 70,
    price_as_of: '2026-12-19',
    lens: null,
    rationale: null,
    nodes: [
      node('gross_profit', 'Gross profit', 'USD', computed('revenue * gross_margin / 100', ['revenue', 'gross_margin'])),
      node('revenue', 'Revenue', 'USD', computed('prior(revenue) * (1 + growth / 100)', ['revenue', 'growth'])),
      node('growth', 'Growth', 'percent'),
      node('gross_margin', 'Gross margin', 'percent'),
    ],
    derived: [{ name: 'eps', label: 'Earnings per share', unit: 'USD per share' }],
    base_year: { gross_profit: 19_911_000_000, revenue: 46_398_000_000, gross_margin: 42.9 },
    cases: [valuedCase('bull', 52_000_000_000), valuedCase('base'), valuedCase('bear', 40_000_000_000)],
    warnings: [],
    ...changes,
  }
}

export function verdict(changes: Partial<Verdict> = {}): Verdict {
  return {
    company: 'NKE',
    state: 'passed',
    conclusion: 'investable',
    business_fundamentals: 'passes',
    management: 'passes',
    lens: 'quality-growth',
    body: '**Is the team stable?** Yes.',
    findings: [],
    needs_renewal: false,
    rests_on: 'FY2026',
    returns: { bull: 12, base: 8.4, bear: -2 },
    returns_note: 'The projected returns inform the reader and never change the conclusion.',
    projection_changed_since: false,
    ...changes,
  }
}

/** What the service answers for a company without a verdict. */
export const noVerdict = () =>
  verdict({
    state: 'missing',
    conclusion: null,
    business_fundamentals: null,
    management: null,
    lens: null,
    body: null,
    rests_on: null,
  })

type Tracked = ProjectionTracking['cases'][number]['assumptions'][number]

export function tracked(node: string, changes: Partial<Tracked> = {}): Tracked {
  return {
    node,
    label: 'Growth',
    unit: 'percent',
    better: 'higher',
    reported: { source: 'metric', name: 'revenue_growth', period_type: 'FY' },
    status: 'no_data',
    reason: '',
    completed: null,
    in_progress: null,
    ...changes,
  }
}

/** The base case's tracking only: an unvalued case is absent from the answer. */
export function tracking(assumptions: Tracked[]): ProjectionTracking {
  return {
    company: 'NKE',
    base_fiscal_year: 2026,
    rule: 'The rule, exactly as the service words it.',
    tolerance: { relative_pct: 5, points_for_percent: 1 },
    cases: [{ case: 'base', counts: { ahead: 0, on_track: 0, behind: 0, no_data: 0 }, assumptions }],
  }
}

type Listed = ProjectionList['projections'][number]

const listedCase = (name: CaseName, yearly_return_pct: number, behind: number): Listed['cases'][number] => ({
  case: name,
  yearly_return_pct,
  share_price: 100,
  counts: { ahead: 1, on_track: 2, behind, no_data: 4 },
})

export function listed(changes: Partial<Listed> = {}): Listed {
  return {
    company: 'NKE',
    name: 'NIKE, Inc.',
    base_fiscal_year: 2026,
    state: 'proposed',
    settled_at: null,
    cases: [listedCase('bull', 12, 0), listedCase('base', 8.4, 3), listedCase('bear', -2, 5)],
    ...changes,
  }
}

export function projectionList(projections = [listed()], more = 0): ProjectionList {
  return { rule: 'The rule.', projections, total: projections.length + more, more }
}

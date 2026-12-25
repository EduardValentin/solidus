import type { FigureExplanation, TermEntry } from '../../api/explanations.ts'

export function formula(changes: Partial<Formula> = {}): Formula {
  return {
    text: 'net_income / equity',
    fiscal_year: 2026,
    fiscal_quarter: null,
    inputs: [input(), input({ name: 'equity', label: 'Equity', value: 14_000e6, text: '14,000' })],
    result: 23.1,
    result_text: '23.1%',
    ...changes,
  }
}

export function input(changes: Partial<Formula['inputs'][number]> = {}): Formula['inputs'][number] {
  return {
    name: 'net_income',
    label: 'Net income',
    unit: 'USD',
    value: 3_219e6,
    status: 'resolved',
    counted_as_zero: false,
    text: '3,219',
    ...changes,
  }
}

export function history(changes: Partial<History> = {}): History {
  return {
    period_type: 'FY',
    periods: 10,
    lowest: { value: 17.4, fiscal_year: 2018, text: '17.4%' },
    median: 31.2,
    median_text: '31.2%',
    highest: { value: 55.6, fiscal_year: 2021, text: '55.6%' },
    latest: { value: 23.1, fiscal_year: 2026, text: '23.1%' },
    position: 'below_median',
    ...changes,
  }
}

export function peer(changes: Partial<Peer> = {}): Peer {
  return {
    company: 'DECK',
    name: 'Deckers Outdoor',
    value: 39.5,
    fiscal_year: 2025,
    text: '39.5%',
    missing: null,
    ...changes,
  }
}

export function explanation(changes: Partial<FigureExplanation> = {}): FigureExplanation {
  return {
    address: { company: 'NKE', source: 'metric', name: 'return_on_equity', period_type: 'FY' },
    label: 'Return on equity',
    unit: 'percent',
    entry: {
      what: 'Profit earned on the money the owners have in the company.',
      why_it_matters: 'It shows how hard that money works.',
      watch_out: 'Buybacks can raise it.',
    },
    formula: formula(),
    history: history(),
    peers: [peer()],
    ...changes,
  }
}

export function term(changes: Partial<TermEntry> = {}): TermEntry {
  return {
    key: 'line',
    label: 'Line chart',
    what: 'A value over time.',
    why_it_matters: 'It shows the direction.',
    watch_out: null,
    ...changes,
  }
}

type Formula = NonNullable<FigureExplanation['formula']>
type History = NonNullable<FigureExplanation['history']>
type Peer = FigureExplanation['peers'][number]

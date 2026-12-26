import type { PanelData } from '../../api/panels.ts'
import { shownPeriodType } from '../../features/explanations/shownPeriodType.ts'

/** The latest years, every period, or two period labels with all between them. */
export type ChartRange = { last: number } | 'all' | { from: string; to: string }

type Periods = PanelData['periods']

export const DEFAULT_RANGE = { last: 5 }
const QUICK_YEARS = [1, 3, 5, 10]
const QUARTERS_IN_A_YEAR = 4

/** How many of the periods a panel shows make a year. */
export function periodsPerYear(data: PanelData): number {
  return shownPeriodType(data) === 'Q' ? QUARTERS_IN_A_YEAR : 1
}

/** The places of the first and the last period of a range; `perYear` is how many periods make a year. */
export function periodsIn(range: ChartRange, periods: Periods, perYear: number): [first: number, last: number] {
  const end = periods.length - 1
  if (range === 'all') return [0, end]
  if ('last' in range) return [Math.max(0, periods.length - range.last * perYear), end]

  const first = periods.findIndex((period) => period.label === range.from)
  const last = periods.findIndex((period) => period.label === range.to)
  return first === -1 || last === -1 ? periodsIn(DEFAULT_RANGE, periods, perYear) : [first, last]
}

export function rangeWords(periods: Periods): string {
  const ends = new Set([periods.at(0)?.label, periods.at(-1)?.label])
  return [...ends].filter(Boolean).join(' – ')
}

/** The ranges offered by one press: the years the periods cover, then all of them. */
export function quickRanges(count: number, perYear: number): ChartRange[] {
  return [...QUICK_YEARS.filter((years) => years * perYear <= count).map((last) => ({ last })), 'all']
}

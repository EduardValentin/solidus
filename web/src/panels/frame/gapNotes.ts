import type { Level, PanelData } from '../../api/panels.ts'
import { periodsIn, type ChartRange } from '../chart/chartRange.ts'
import { hasPlot } from '../registry.ts'
import { periodsAt } from './levels.ts'

const QUARTERS_IN_A_YEAR = 4

/** The notes that concern a year the panel draws; every one when it draws no year at all. */
export function gapWords(data: PanelData, type: string, level: Level, range: ChartRange): string | null {
  const drawn = new Set(drawnYears(data, type, level, range))
  const shown = (data.gap_notes ?? []).filter(
    ({ fiscal_years }) => drawn.size === 0 || fiscal_years.some((year) => drawn.has(year)),
  )
  return shown.map(({ text }) => text).join(' ') || null
}

function drawnYears({ periods, table, period_type }: PanelData, type: string, level: Level, range: ChartRange) {
  if (table) {
    const columns = table.columns.flatMap((column) => /^FY(\d{4})/.exec(column)?.[1] ?? []).map(Number)
    return periodsAt(level, columns.toSorted((first, second) => first - second))
  }
  if (level !== 'trend' || !hasPlot(type)) return periodsAt(level, periods).map((period) => period.fiscal_year)
  const [first, last] = periodsIn(range, periods, period_type === 'Q' ? QUARTERS_IN_A_YEAR : 1)
  return periods.slice(first, last + 1).map((period) => period.fiscal_year)
}

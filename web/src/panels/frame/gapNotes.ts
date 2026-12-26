import type { Level, PanelData } from '../../api/panels.ts'
import { periodsIn, periodsPerYear, type ChartRange } from '../chart/chartRange.ts'
import { hasPlot } from '../registry.ts'
import { periodsAt } from './levels.ts'

/** Show only notes touching a year on the panel, or all notes when it draws no year. */
export function gapNotes(data: PanelData, level: Level, range: ChartRange) {
  const drawn = new Set(drawnYears(data, data.type, level, range))
  return (data.gap_notes ?? [])
    .filter(({ fiscal_years }) => drawn.size === 0 || fiscal_years.some((year) => drawn.has(year)))
    .map(({ text }) => text)
}

function drawnYears(data: PanelData, type: string, level: Level, range: ChartRange) {
  const { periods, table } = data
  if (table) {
    const columns = table.columns.flatMap((column) => /^FY(\d{4})/.exec(column)?.[1] ?? []).map(Number)
    return periodsAt(
      level,
      columns.toSorted((first, second) => first - second),
    )
  }
  if (level !== 'trend' || !hasPlot(type)) return periodsAt(level, periods).map((period) => period.fiscal_year)
  const [first, last] = periodsIn(range, periods, periodsPerYear(data))
  return periods.slice(first, last + 1).map((period) => period.fiscal_year)
}

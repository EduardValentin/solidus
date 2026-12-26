import type { Level, PanelData } from '../../api/panels.ts'
import { periodsIn, periodsPerYear, type ChartRange } from '../chart/chartRange.ts'
import { hasPlot } from '../registry.ts'
import { periodsAt } from './levels.ts'

const MOST_NAMED = 3

/** The notes that concern a year the panel draws; every one when it draws no year at all. */
export function gapWords(data: PanelData, type: string, level: Level, range: ChartRange): string | null {
  const drawn = new Set(drawnYears(data, type, level, range))
  const shown = (data.gap_notes ?? []).filter(
    ({ fiscal_years }) => drawn.size === 0 || fiscal_years.some((year) => drawn.has(year)),
  )
  return gapLine(shown) || null
}

/** The service's own line: three line items by name and the rest counted, then every year end that moved. */
function gapLine(notes: NonNullable<PanelData['gap_notes']>) {
  const textsOf = (kind: string) => notes.filter((note) => note.kind === kind).map(({ text }) => text)
  const items = textsOf('line_item').map((text) => text.replace(/\.$/, ''))
  const left = items.length - MOST_NAMED
  const named = left > 0 ? [...items.slice(0, MOST_NAMED), `${left} more line item${left === 1 ? '' : 's'}`] : items
  const line = named.length > 0 ? [`${named.join('; ')}.`] : []
  return [...line, ...textsOf('year_end')].join(' ')
}

function drawnYears(data: PanelData, type: string, level: Level, range: ChartRange) {
  const { periods, table } = data
  if (table) {
    const columns = table.columns.flatMap((column) => /^FY(\d{4})/.exec(column)?.[1] ?? []).map(Number)
    return periodsAt(level, columns.toSorted((first, second) => first - second))
  }
  if (level !== 'trend' || !hasPlot(type)) return periodsAt(level, periods).map((period) => period.fiscal_year)
  const [first, last] = periodsIn(range, periods, periodsPerYear(data))
  return periods.slice(first, last + 1).map((period) => period.fiscal_year)
}

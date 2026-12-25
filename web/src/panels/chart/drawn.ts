import type { PanelData, PanelSeries } from '../../api/panels.ts'
import { markScale } from '../../ui/format.ts'
import type { Mark } from './marks.ts'

const LATEST_PERIODS = 5

export type Side = 'left' | 'right'
export type Shape = 'bar' | 'line' | 'diamond'

/** One series as a chart draws it: how it looks, the axis it belongs to and how its labels are written. */
export type Drawn = {
  key: string
  label: string
  unit: string
  shape: Shape
  side: Side
  mark: Mark
  values: (number | null)[]
  scale: ReturnType<typeof markScale>
}

type Look = { shape: Shape; side: Side; mark: Mark }

/** The periods a level shows: the latest five at Trend, all of them at All data. */
export function shownAt(level: 'trend' | 'all_data', data: PanelData): PanelData {
  if (level === 'all_data') return data
  return {
    ...data,
    periods: data.periods.slice(-LATEST_PERIODS),
    series: data.series.map((each) => ({ ...each, points: each.points.slice(-LATEST_PERIODS) })),
  }
}

/** The series that have a value to draw. A series keeps its look whatever the others hold. */
export function drawnSeries(series: PanelSeries[], look: (each: PanelSeries, index: number) => Look): Drawn[] {
  const drawn = series
    .map((each, index) => ({
      key: `s${index}`,
      label: each.label,
      unit: each.unit ?? '',
      values: each.points.map((point) => point.value),
      ...look(each, index),
    }))
    .filter((each) => each.values.some((value) => value !== null))

  return drawn.map((each) => {
    const together = drawn.filter((other) => other.side === each.side && other.unit === each.unit)
    return { ...each, scale: markScale(together.flatMap((other) => other.values), each.unit) }
  })
}

export function chartRows(periods: PanelData['periods'], drawn: Drawn[]) {
  return periods.map((period, index) => ({
    period: period.label,
    ...Object.fromEntries(drawn.map((each) => [each.key, each.values[index]])),
  }))
}

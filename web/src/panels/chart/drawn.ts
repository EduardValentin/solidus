import type { PanelData, PanelSeries } from '../../api/panels.ts'
import { markScale } from '../../ui/format.ts'
import { seriesOn } from './chartViews.ts'
import type { Mark } from './marks.ts'

export type Side = 'left' | 'right'
export type Shape = 'bar' | 'line' | 'diamond'

/** One series as a chart draws it: how it looks, the axis it belongs to and how its labels are written. */
export type Drawn = {
  /** Its name inside Recharts, which reads a dot as a path. */
  key: string
  /** Its name in the service's answer. */
  seriesKey: string
  label: string
  unit: string
  shape: Shape
  side: Side
  mark: Mark
  values: (number | null)[]
  scale: ReturnType<typeof markScale>
}

export type LegendEntry = Drawn & { on: boolean }

export type LookOf = (each: PanelSeries, index: number) => { shape: Shape; side: Side; mark: Mark }

/**
 * The series that have a value in any period, cut to the range. A series keeps its shape and mark whatever is
 * off. Its scale fits the series that are on, and a lone axis is the left one.
 */
export function legendEntries(
  series: PanelSeries[],
  look: LookOf,
  off: string[],
  inRange: <T>(byPeriod: T[]) => T[],
): LegendEntry[] {
  const drawable = series
    .map((each, index) => ({
      key: `s${index}`,
      seriesKey: each.key,
      label: each.label,
      unit: each.unit ?? '',
      values: each.points.map((point) => point.value),
      ...look(each, index),
    }))
    .filter((each) => each.values.some((value) => value !== null))
  const on = seriesOn(off, drawable.map((each) => each.seriesKey))
  const entries = drawable.map((each) => ({
    ...each,
    values: inRange(each.values),
    on: on.includes(each.seriesKey),
  }))
  const leftIsEmpty = entries.every((each) => !each.on || each.side === 'right')

  return entries.map((each) => {
    const together = entries.filter(
      (other) => (other.on || other === each) && other.side === each.side && other.unit === each.unit,
    )
    return {
      ...each,
      side: leftIsEmpty ? 'left' : each.side,
      scale: markScale(together.flatMap((other) => other.values), each.unit),
    }
  })
}

export function chartRows(periods: PanelData['periods'], drawn: Drawn[]) {
  return periods.map((period, index) => ({
    period: period.label,
    ...Object.fromEntries(drawn.map((each) => [each.key, each.values[index]])),
  }))
}

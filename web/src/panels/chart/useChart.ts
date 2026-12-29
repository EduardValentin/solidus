import type { PanelData } from '../../api/panels.ts'
import { periodsIn, periodsPerYear, type ChartRange } from './chartRange.ts'
import { chartViewKey, chooseRange, showAllSeries, toggleSeries, toggleTable, useChartView } from './chartViews.ts'
import { legendEntries, type Drawn, type LegendEntry, type LookOf } from './drawn.ts'

export type Chart = {
  legend: LegendEntry[]
  drawn: Drawn[]
  /** The periods of the range, and in them every series that is not turned off. */
  shown: Pick<PanelData, 'periods' | 'series'>
  range: ChartRange
  /** How many periods make a year: four of quarters. */
  perYear: number
  toggle: (seriesKey: string) => void
  showAll: () => void
  tableOpen: boolean
  toggleTable: () => void
  chooseRange: (range: ChartRange) => void
}

/** What a chart of any type draws: its series that are on, over the range chosen, and the ways to change both. */
export function useChart(data: PanelData, look: LookOf): Chart {
  const key = chartViewKey(data)
  const { off, range, tableOpen = false } = useChartView(key)
  const perYear = periodsPerYear(data)
  const [first, last] = periodsIn(range, data.periods, perYear)
  const inRange = <T>(byPeriod: T[]) => byPeriod.slice(first, last + 1)

  const legend = legendEntries(data.series, look, off, inRange)
  const turnedOff = legend.filter((each) => !each.on).map((each) => each.seriesKey)
  const seriesKeys = legend.map((each) => each.seriesKey)

  return {
    legend,
    tableOpen,
    toggleTable: () => toggleTable(key),
    drawn: legend.filter((each) => each.on),
    shown: {
      periods: inRange(data.periods),
      series: data.series
        .filter((each) => !turnedOff.includes(each.key))
        .map((each) => ({ ...each, points: inRange(each.points) })),
    },
    range,
    perYear,
    toggle: (seriesKey) => toggleSeries(key, seriesKey, seriesKeys),
    showAll: () => showAllSeries(key),
    chooseRange: (next) => chooseRange(key, next),
  }
}

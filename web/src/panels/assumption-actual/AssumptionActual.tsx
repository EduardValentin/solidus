import { LineChart } from 'recharts'

import type { PanelData } from '../../api/panels.ts'
import { ChartPanel } from '../chart/ChartPanel.tsx'
import { ASSUMED_MARK, lineMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import { useChart } from '../chart/useChart.ts'
import { DataTable } from '../frame/DataTable.tsx'
import type { PanelProps } from '../registry.ts'

const isAssumed = (each: { role: string | null }) => each.role === 'assumed'

export function AssumptionActual({ data: answer, level, larger, rowActions }: PanelProps) {
  const data = namedByRole(answer)
  const chart = useChart(data, (each) =>
    isAssumed(each)
      ? { shape: 'diamond', side: 'left', mark: ASSUMED_MARK }
      : { shape: 'line', side: 'left', mark: lineMark(0) },
  )
  const plot = { periods: chart.shown.periods, drawn: chart.drawn }

  return (
    <ChartPanel
      data={data}
      level={level}
      chart={chart}
      larger={larger}
      rowActions={rowActions}
      beside={
        level === 'trend' && <DataTable title={`${data.title}, two latest years`} data={twoLatestYears(data)} rowActions={rowActions} />
      }
    >
      <LineChart {...chartProps(plot)}>
        <PlotContents {...plot} />
      </LineChart>
    </ChartPanel>
  )
}

/** Both series measure the figure the title names, so each is called by its role. */
function namedByRole(data: PanelData): PanelData {
  return {
    ...data,
    series: data.series.map((each) => ({ ...each, label: isAssumed(each) ? 'Assumed' : 'Actual' })),
  }
}

/** The two latest years with an actual value; the two latest of all when no year has one. */
function twoLatestYears(data: PanelData): PanelData {
  const actual = data.series.find((each) => !isAssumed(each))
  const latest = actual?.points.findLastIndex((point) => point.value !== null) ?? -1
  const end = latest === -1 ? data.periods.length : latest + 1
  const start = Math.max(0, end - 2)
  return {
    ...data,
    periods: data.periods.slice(start, end),
    series: data.series.map((each) => ({ ...each, points: each.points.slice(start, end) })),
  }
}

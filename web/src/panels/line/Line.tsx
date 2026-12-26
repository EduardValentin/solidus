import { LineChart } from 'recharts'

import { ChartPanel } from '../chart/ChartPanel.tsx'
import { lineMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import { useChart } from '../chart/useChart.ts'
import type { PanelProps } from '../registry.ts'

export function Line({ data, level, larger, rowActions }: PanelProps) {
  const leftUnit = data.series.find((each) => each.missing === null)?.unit
  const chart = useChart(data, (each, index) => ({
    shape: 'line',
    side: each.unit === leftUnit ? 'left' : 'right',
    mark: lineMark(index),
  }))
  const plot = { periods: chart.shown.periods, drawn: chart.drawn }

  return (
    <ChartPanel data={data} level={level} chart={chart} larger={larger} rowActions={rowActions}>
      <LineChart {...chartProps(plot)}>
        <PlotContents {...plot} />
      </LineChart>
    </ChartPanel>
  )
}

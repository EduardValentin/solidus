import { BarChart } from 'recharts'

import { ChartPanel } from '../chart/ChartPanel.tsx'
import { barMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import { useChart } from '../chart/useChart.ts'
import type { PanelProps } from '../registry.ts'

/** The history of one figure, as bars with their values. */
export function Figure({ data, level, larger, rowActions }: PanelProps) {
  const chart = useChart(data, () => ({ shape: 'bar', side: 'left', mark: barMark(0) }))
  const plot = { periods: chart.shown.periods, drawn: chart.drawn }

  return (
    <ChartPanel data={data} level={level} chart={chart} larger={larger} rowActions={rowActions}>
      <BarChart {...chartProps(plot)} stackOffset="sign">
        <PlotContents {...plot} />
      </BarChart>
    </ChartPanel>
  )
}

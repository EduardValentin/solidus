import { ComposedChart } from 'recharts'

import { ChartPanel } from '../chart/ChartPanel.tsx'
import { barMark, overlaidMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import { useChart } from '../chart/useChart.ts'
import type { PanelProps } from '../registry.ts'

export function BarLine({ data, level, larger, rowActions }: PanelProps) {
  const lines = data.series.filter((each) => each.axis === 'line').map((each) => each.key)
  const bars = data.series.filter((each) => each.axis !== 'line').map((each) => each.key)
  const chart = useChart(data, (each) =>
    each.axis === 'line'
      ? { shape: 'line', side: 'right', mark: overlaidMark(lines.indexOf(each.key)) }
      : { shape: 'bar', side: 'left', mark: barMark(bars.indexOf(each.key)) },
  )
  const plot = { periods: chart.shown.periods, drawn: chart.drawn }

  return (
    <ChartPanel data={data} level={level} chart={chart} larger={larger} rowActions={rowActions}>
      <ComposedChart {...chartProps(plot)}>
        <PlotContents {...plot} />
      </ComposedChart>
    </ChartPanel>
  )
}

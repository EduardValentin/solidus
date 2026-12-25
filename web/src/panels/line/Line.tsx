import { LineChart } from 'recharts'

import { ChartPanel } from '../chart/ChartPanel.tsx'
import { drawnSeries, shownAt } from '../chart/drawn.ts'
import { lineMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import type { PanelProps } from '../registry.ts'

export function Line({ data, level }: PanelProps) {
  const shown = shownAt(level, data)
  const leftUnit = data.series.find((each) => each.missing === null)?.unit
  const drawn = drawnSeries(shown.series, (each, index) => ({
    shape: 'line',
    side: each.unit === leftUnit ? 'left' : 'right',
    mark: lineMark(index),
  }))
  const plot = { periods: shown.periods, drawn }

  return (
    <ChartPanel data={data} shown={shown} level={level} drawn={drawn}>
      <LineChart {...chartProps(plot)}>
        <PlotContents {...plot} />
      </LineChart>
    </ChartPanel>
  )
}

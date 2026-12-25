import { BarChart } from 'recharts'

import { ChartPanel } from '../chart/ChartPanel.tsx'
import { drawnSeries, shownAt } from '../chart/drawn.ts'
import { barMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import type { PanelProps } from '../registry.ts'

/** The history of one figure, as bars with their values. */
export function Figure({ data, level }: PanelProps) {
  const shown = shownAt(level, data)
  const drawn = drawnSeries(shown.series, () => ({ shape: 'bar', side: 'left', mark: barMark(0) }))
  const plot = { periods: shown.periods, drawn }

  return (
    <ChartPanel data={data} shown={shown} level={level} drawn={drawn}>
      <BarChart {...chartProps(plot)} stackOffset="sign">
        <PlotContents {...plot} />
      </BarChart>
    </ChartPanel>
  )
}

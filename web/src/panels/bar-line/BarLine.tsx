import { ComposedChart } from 'recharts'

import { ChartPanel } from '../chart/ChartPanel.tsx'
import { drawnSeries, shownAt } from '../chart/drawn.ts'
import { withLatest, withUnit } from '../chart/Legend.tsx'
import { barMark, overlaidMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import type { PanelProps } from '../registry.ts'

export function BarLine({ data, level }: PanelProps) {
  const shown = shownAt(level, data)
  const lines = data.series.filter((each) => each.axis === 'line').map((each) => each.key)
  const bars = data.series.filter((each) => each.axis !== 'line').map((each) => each.key)
  const drawn = drawnSeries(shown.series, (each) =>
    each.axis === 'line'
      ? { shape: 'line', side: 'right', mark: overlaidMark(lines.indexOf(each.key)) }
      : { shape: 'bar', side: 'left', mark: barMark(bars.indexOf(each.key)) },
  )
  const plot = { periods: shown.periods, drawn }

  return (
    <ChartPanel
      data={data}
      shown={shown}
      level={level}
      drawn={drawn}
      legend={(each) => (each.shape === 'line' ? withLatest(each, shown.periods) : withUnit(each))}
    >
      <ComposedChart {...chartProps(plot)}>
        <PlotContents {...plot} />
      </ComposedChart>
    </ChartPanel>
  )
}

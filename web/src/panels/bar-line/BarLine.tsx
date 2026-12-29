import { ChartPanel } from '../chart/ChartPanel.tsx'
import { pairedBarMark, overlaidMark } from '../chart/marks.ts'
import { useChart } from '../chart/useChart.ts'
import type { PanelProps } from '../registry.ts'

export function BarLine(props: PanelProps) {
  const { data } = props
  const lines = data.series.filter((each) => each.axis === 'line').map((each) => each.key)
  const bars = data.series.filter((each) => each.axis !== 'line').map((each) => each.key)
  const chart = useChart(data, (each) =>
    each.axis === 'line'
      ? { shape: 'line', side: 'right', mark: overlaidMark(lines.indexOf(each.key)) }
      : { shape: 'bar', side: 'left', mark: pairedBarMark(bars.indexOf(each.key)) },
  )

  return <ChartPanel {...props} chart={chart} />
}

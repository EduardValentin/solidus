import { ChartPanel } from '../chart/ChartPanel.tsx'
import { lineMark } from '../chart/marks.ts'
import { useChart } from '../chart/useChart.ts'
import type { PanelProps } from '../registry.ts'

export function Line(props: PanelProps) {
  const { data } = props
  const leftUnit = data.series.find((each) => each.missing === null)?.unit
  const chart = useChart(data, (each, index) => ({
    shape: 'line',
    side: each.unit === leftUnit ? 'left' : 'right',
    mark: lineMark(index),
  }))

  return <ChartPanel {...props} chart={chart} />
}

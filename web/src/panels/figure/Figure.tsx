import { ChartPanel } from '../chart/ChartPanel.tsx'
import { barMark } from '../chart/marks.ts'
import { useChart } from '../chart/useChart.ts'
import type { PanelProps } from '../registry.ts'

/** The history of one figure, as bars with their values. */
export function Figure(props: PanelProps) {
  const { data } = props
  const chart = useChart(data, () => ({ shape: 'bar', side: 'left', mark: barMark(0) }))

  return <ChartPanel {...props} chart={chart} />
}

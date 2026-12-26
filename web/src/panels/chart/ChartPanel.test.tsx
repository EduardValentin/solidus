import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { panelData } from '../testing.ts'
import { ChartDialogs } from './chartDialogs.ts'
import { ChartPanel } from './ChartPanel.tsx'
import { lineMark } from './marks.ts'
import type { PlotProps } from './Plot.tsx'
import { useChart } from './useChart.ts'

const data = panelData()

function OwnPlot({ drawn, periods }: PlotProps) {
  return <p>{`${drawn.length} series over ${periods.length} periods`}</p>
}

function Chart() {
  const chart = useChart(data, () => ({ shape: 'line', side: 'left', mark: lineMark(0) }))
  return <ChartPanel data={data} level="trend" stacked={false} chart={chart} plot={OwnPlot} />
}

describe('ChartPanel', () => {
  it('draws a chart’s own plot, in the panel and in the larger view its frame asks for', () => {
    render(
      <ChartDialogs value={{ larger: { onClose: () => {} } }}>
        <Chart />
      </ChartDialogs>,
    )

    expect(screen.getAllByText('1 series over 3 periods')).toHaveLength(2)
  })
})

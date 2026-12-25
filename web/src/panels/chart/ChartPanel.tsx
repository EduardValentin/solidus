import type { ReactElement, ReactNode } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { DataTable } from '../frame/DataTable.tsx'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import type { PanelProps } from '../registry.ts'
import { Legend } from './Legend.tsx'
import { NotDrawn } from './NotDrawn.tsx'
import { PlotArea } from './Plot.tsx'
import { RangeControl } from './RangeControl.tsx'
import type { Chart } from './useChart.ts'

type Props = {
  data: PanelData
  level: PanelProps['level']
  chart: Chart
  beside?: ReactNode
  table?: ReactNode
  children: ReactElement
}

/** What every chart has around it: the legend, what is not drawn, and at All data the exact values. */
export function ChartPanel({ data, level, chart, beside, table, children }: Props) {
  const { legend, shown } = chart
  const allData = level === 'all_data'
  const periods = [...new Set([shown.periods.at(0)?.label, shown.periods.at(-1)?.label])].join(' to ')
  const values = `The exact values are in the table ${allData ? 'below' : 'at the level All data'}.`

  return (
    <>
      {legend.length > 0 && (
        <>
          <Legend entries={legend} onToggle={chart.toggle} onShowAll={chart.showAll} />
          <div className={beside ? 'my-auto grid items-center gap-x-40 @min-[791px]:grid-cols-[1.55fr_1fr]' : 'my-auto'}>
            <div
              data-chart
              role="img"
              aria-label={`Chart of ${data.title}, ${periods}. ${values}`}
              className="h-plot min-w-0"
            >
              <PlotArea>{children}</PlotArea>
            </div>
            {beside}
          </div>
          {data.periods.length > 0 && <RangeControl periods={data.periods} chart={chart} />}
        </>
      )}
      {!allData && <NotDrawn shown={shown} />}
      <MissingSeries series={data.series} />
      {allData && (table ?? <DataTable title={`${data.title}, exact values`} data={data} />)}
    </>
  )
}

import type { ReactElement, ReactNode } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { Dialog } from '../../ui/Dialog.tsx'
import { DataTable } from '../frame/DataTable.tsx'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import type { PanelProps } from '../registry.ts'
import { Inspect } from './Inspect.tsx'
import { Legend } from './Legend.tsx'
import { NotDrawn } from './NotDrawn.tsx'
import { PlotArea } from './Plot.tsx'
import { RangeControl } from './RangeControl.tsx'
import type { Chart } from './useChart.ts'

type Props = {
  data: PanelData
  level: PanelProps['level']
  larger: PanelProps['larger']
  rowActions: PanelProps['rowActions']
  chart: Chart
  beside?: ReactNode
  table?: ReactNode
  children: ReactElement
}

/** What every chart has around it: the legend, what is not drawn, and at All data the exact values. */
export function ChartPanel({ data, level, larger, rowActions, chart, beside, table, children }: Props) {
  const { legend, shown } = chart
  const allData = level === 'all_data'
  const names = <Legend entries={legend} onToggle={chart.toggle} onShowAll={chart.showAll} />
  const range = data.periods.length > 0 && <RangeControl periods={data.periods} chart={chart} />

  return (
    <>
      {legend.length > 0 && (
        <>
          {names}
          <div className={beside ? 'grid items-center gap-x-40 @min-[791px]:grid-cols-[1.55fr_1fr]' : ''}>
            <Inspect title={data.title} chart={chart} dragsLevel className="h-plot">
              <PlotArea>{children}</PlotArea>
            </Inspect>
            {beside}
          </div>
          {range}
          {larger && (
            <Dialog open wide title={data.title} closeBesideTitle="Close" onClose={larger.onClose}>
              <div className="flex flex-col">
                {names}
                <Inspect
                  title={data.title}
                  chart={chart}
                  dragsLevel={false}
                  className="h-[calc(var(--size-plot)+var(--size-number))]"
                >
                  <PlotArea>{children}</PlotArea>
                </Inspect>
                {range}
                <NotDrawn shown={shown} />
              </div>
            </Dialog>
          )}
        </>
      )}
      {!allData && <NotDrawn shown={shown} />}
      <MissingSeries series={data.series} />
      {allData && (table ?? <DataTable title={`${data.title}, exact values`} data={data} rowActions={rowActions} />)}
    </>
  )
}

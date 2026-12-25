import type { ReactElement, ReactNode } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { DataTable } from '../frame/DataTable.tsx'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import type { PanelProps } from '../registry.ts'
import type { Drawn } from './drawn.ts'
import { Legend } from './Legend.tsx'
import { NotDrawn } from './NotDrawn.tsx'
import { PlotArea } from './Plot.tsx'

type Props = {
  data: PanelData
  shown: PanelData
  level: PanelProps['level']
  drawn: Drawn[]
  legend?: (each: Drawn) => string
  beside?: ReactNode
  table?: ReactNode
  children: ReactElement
}

/** What every chart has around it: the legend, what is not drawn, and at All data the exact values. */
export function ChartPanel({ data, shown, level, drawn, legend, beside, table, children }: Props) {
  const allData = level === 'all_data'
  const periods = [...new Set([shown.periods.at(0)?.label, shown.periods.at(-1)?.label])].join(' to ')
  const values = `The exact values are in the table ${allData ? 'below' : 'at the level All data'}.`

  return (
    <>
      {drawn.length > 0 && (
        <>
          <Legend drawn={drawn} words={legend} />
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
        </>
      )}
      {!allData && <NotDrawn shown={shown} />}
      <MissingSeries series={data.series} />
      {allData && (table ?? <DataTable title={`${data.title}, exact values`} data={data} />)}
    </>
  )
}

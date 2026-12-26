import { BarChart } from 'recharts'

import type { PanelSeries, TableData } from '../../api/panels.ts'
import { newestFirst } from '../built-table/periodOrder.ts'
import { ChartPanel } from '../chart/ChartPanel.tsx'
import { Swatch } from '../chart/Legend.tsx'
import { barMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import { useChart } from '../chart/useChart.ts'
import { CellTable } from '../frame/CellTable.tsx'
import type { PanelProps } from '../registry.ts'
import { Members } from './Members.tsx'

export function Bar({ data, level, stacked, larger, rowActions }: PanelProps) {
  const chart = useChart(data, (_, index) => ({ shape: 'bar', side: 'left', mark: barMark(index) }))
  const { members, table } = data
  const plot = { periods: chart.shown.periods, drawn: chart.drawn, stacked }
  // A member keeps its swatch while its series is turned off: the table does not follow the chart's filter.
  const markOf = (member: string) => {
    const entry = chart.legend.find((each) => each.label === member)
    return (
      entry && (
        <span className="mr-6 inline-flex align-middle">
          <Swatch entry={{ ...entry, on: true }} />
        </span>
      )
    )
  }

  return (
    <ChartPanel
      data={data}
      level={level}
      chart={chart}
      larger={larger}
      rowActions={rowActions}
      beside={level === 'trend' && members?.length ? <Members data={data} members={members} markOf={markOf} /> : undefined}
      table={
        table?.rows.length ? (
          <CellTable
            ticker={data.company}
            table={newestFirst(withMemberFigures(table, data.series))}
            corner="USD millions, %"
            markOf={markOf}
            rowActions={rowActions}
          />
        ) : undefined
      }
    >
      <BarChart {...chartProps(plot)} stackOffset="sign">
        <PlotContents {...plot} />
      </BarChart>
    </ChartPanel>
  )
}

/** The service gives a breakdown's rows no figure, so a row named like a series stands for that series' figure. */
function withMemberFigures(table: TableData, series: PanelSeries[]): TableData {
  const figures = new Map(series.map((each) => [each.label, each.figure]))
  return {
    ...table,
    rows: table.rows.map((row) => ({ ...row, figure: row.figure ?? figures.get(row.cells[0].text) ?? null })),
  }
}

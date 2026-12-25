import { BarChart } from 'recharts'

import type { PanelSeries, TableData } from '../../api/panels.ts'
import { ChartPanel } from '../chart/ChartPanel.tsx'
import { drawnSeries, shownAt } from '../chart/drawn.ts'
import { withLatest } from '../chart/Legend.tsx'
import { barMark } from '../chart/marks.ts'
import { chartProps, PlotContents } from '../chart/Plot.tsx'
import { CellTable } from '../frame/CellTable.tsx'
import type { PanelProps } from '../registry.ts'
import { Members } from './Members.tsx'

export function Bar({ data, level, stacked }: PanelProps) {
  const shown = shownAt(level, data)
  const drawn = drawnSeries(shown.series, (_, index) => ({ shape: 'bar', side: 'left', mark: barMark(index) }))
  const { members, table } = data
  const plot = { periods: shown.periods, drawn, stacked }

  return (
    <ChartPanel
      data={data}
      shown={shown}
      level={level}
      drawn={drawn}
      // A thin part of a stack has no room for its label, so the legend holds the latest values.
      legend={stacked ? (each) => withLatest(each) : undefined}
      beside={level === 'trend' && members?.length ? <Members data={data} members={members} /> : undefined}
      table={
        table?.rows.length ? (
          <CellTable
            ticker={data.company}
            table={newestFirst(withMemberFigures(table, data.series))}
            corner="USD millions, %"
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

function newestFirst(table: TableData): TableData {
  const turned = <T,>([name, ...years]: T[]) => [name, ...years.toReversed()]
  return {
    ...table,
    columns: turned(table.columns),
    rows: table.rows.map((row) => ({ ...row, cells: turned(row.cells) })),
  }
}

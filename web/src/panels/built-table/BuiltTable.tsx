import type { TableData } from '../../api/panels.ts'
import { CellTable } from '../frame/CellTable.tsx'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import { TableNotes } from '../frame/TableNotes.tsx'
import type { PanelProps } from '../registry.ts'
import { periodOrder } from './periodOrder.ts'

const TREND_ROWS = 8
const TREND_PERIODS = 5

/** A table the service built: every cell is its own text, in the service's column order. */
export function BuiltTable({ data, level }: PanelProps) {
  const table = data.table
  if (!table) return <MissingSeries series={data.series} />
  const { shown, newest } = columnsAt(level, table)

  return (
    <>
      <p className="mt-12 mb-0 text-size-caption text-muted">{table.title}</p>
      <CellTable ticker={data.company} table={shown} corner={table.columns[0] || 'Figure'} newest={newest} />
      <TableNotes notes={table.notes} />
      <MissingSeries series={data.series} />
    </>
  )
}

/** At Trend the first rows, and the latest periods when every column is one; the newest is marked. */
function columnsAt(level: PanelProps['level'], table: TableData) {
  const order = table.columns.slice(1).map(periodOrder)
  const periods = order.length > 0 && order.every((each) => each !== null)
  let kept = table.columns.map((_, index) => index)
  if (periods && level === 'trend') {
    const latest = kept.slice(1).sort((left, right) => order[right - 1]! - order[left - 1]!)
    kept = [0, ...latest.slice(0, TREND_PERIODS).sort((left, right) => left - right)]
  }
  const rows = level === 'trend' ? table.rows.slice(0, TREND_ROWS) : table.rows
  const newest = periods ? kept.indexOf(order.indexOf(Math.max(...(order as number[]))) + 1) : -1

  return {
    newest,
    shown: {
      ...table,
      columns: kept.map((index) => table.columns[index]),
      rows: rows.map((row) => ({ ...row, cells: kept.map((index) => row.cells[index]) })),
    },
  }
}

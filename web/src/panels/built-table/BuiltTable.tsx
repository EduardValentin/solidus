import type { TableData } from '../../api/panels.ts'
import { CellTable } from '../frame/CellTable.tsx'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import { TableNotes } from '../frame/TableNotes.tsx'
import type { PanelProps } from '../registry.ts'
import { isOverPeriods, newestFirst } from './periodOrder.ts'

const TREND_ROWS = 8
const TREND_PERIODS = 5

/** A table the service built: every cell is its own text. */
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

/** Periods run from the latest to the oldest. At Trend the first rows and the latest periods are kept. */
function columnsAt(level: PanelProps['level'], table: TableData) {
  const ordered = newestFirst(table)
  const periods = isOverPeriods(table)
  const trend = level === 'trend'
  const width = periods && trend ? TREND_PERIODS + 1 : ordered.columns.length
  const rows = trend ? ordered.rows.slice(0, TREND_ROWS) : ordered.rows

  return {
    newest: periods ? 1 : -1,
    shown: {
      ...ordered,
      columns: ordered.columns.slice(0, width),
      rows: rows.map((row) => ({ ...row, cells: row.cells.slice(0, width) })),
    },
  }
}

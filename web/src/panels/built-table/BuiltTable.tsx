import type { TableData } from '../../api/panels.ts'
import { CellTable } from '../frame/CellTable.tsx'
import { MissingSeries } from '../frame/MissingSeries.tsx'
import { TableNotes } from '../frame/TableNotes.tsx'
import type { PanelProps } from '../registry.ts'
import { isOverPeriods, newestFirst } from './periodOrder.ts'

const TREND_PERIODS = 5

/** A table the service built: every cell is its own text. */
export function BuiltTable({ data, level, rowMarkers, rowActions }: PanelProps) {
  const table = data.table
  if (!table) return <MissingSeries series={data.series} />
  const { shown, newest } = columnsAt(level, table)
  const quarter = table.name === 'quarter_results' ? asQuarterPreview(level, shown) : null

  return (
    <>
      <p className="mt-12 mb-0 text-size-caption text-muted">{quarter?.caption ?? table.title}</p>
      <CellTable
        ticker={data.company}
        table={quarter?.table ?? shown}
        corner={quarter ? '$ millions' : table.columns[0] || 'Figure'}
        newest={newest}
        compact={quarter !== null}
        rowMarkers={rowMarkers}
        rowActions={rowActions}
      />
      <TableNotes notes={table.notes} />
      <MissingSeries series={data.series} />
    </>
  )
}

/** Periods run from the latest to the oldest. At Trend the rows the table names and the latest periods are kept. */
function columnsAt(level: PanelProps['level'], table: TableData) {
  const ordered = newestFirst(table)
  const periods = isOverPeriods(table)
  const trend = level === 'trend'
  const width = periods && trend ? TREND_PERIODS + 1 : ordered.columns.length
  const rows = trend ? ordered.preview_rows.map((place) => ordered.rows[place]) : ordered.rows

  return {
    newest: periods ? 1 : -1,
    shown: {
      ...ordered,
      columns: ordered.columns.slice(0, width),
      rows: rows.map((row) => ({ ...row, cells: row.cells.slice(0, width) })),
    },
  }
}

/**
 * The latest quarter beside the year before: each column is named by its quarter alone, with the end date above
 * the table, and at Trend each row by a short name. All data keeps the full names.
 */
function asQuarterPreview(level: PanelProps['level'], table: TableData) {
  const ended = table.columns[1]?.split(', ended ')[1]
  return {
    caption: ended && level === 'trend' ? `Quarter ended ${ended}` : table.title,
    table: {
      ...table,
      columns: table.columns.map((column) => column.split(', ended ')[0]),
      rows:
        level === 'trend'
          ? table.rows.map(({ cells: [name, ...values], ...row }) => ({
              ...row,
              cells: [{ ...name, text: shortName(name.text) }, ...values],
            }))
          : table.rows,
    },
  }
}

/** A row's name without the explanation in brackets, which its Explain control gives; dollars stay marked. */
const shortName = (name: string) => name.replace(/ \(US dollars\)$/, ' ($)').replace(/ \([^)$]*\)$/, '')

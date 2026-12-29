import type { TableData } from '../../api/panels.ts'
import { Text } from '../../ui/Text.tsx'
import { CellTable } from '../frame/CellTable.tsx'
import { TableNotes } from '../frame/PanelNotes.tsx'
import type { PanelProps } from '../registry.ts'
import { isOverPeriods, newestFirst } from '../frame/periodOrder.ts'

import { StatementHistory } from './StatementHistory.tsx'

const statements = ['income_statement', 'balance_sheet', 'cash_flow', 'quarterly_results']
const TREND_PERIODS = 5

/** A table the service built: every cell is its own text. */
export function BuiltTable({ data, level, rowMarkers, rowActions }: PanelProps) {
  const table = data.table
  if (!table) return <TableNotes data={data} level={level} />
  const { shown, newest, ordered } = columnsAt(level, table)
  const quarter = table.name === 'quarter_results' ? asQuarterPreview(level, shown) : null

  return (
    <>
      {quarter?.caption && (
        <div className="inset-panel pb-3">
          <Text as="p" kind="note">{quarter.caption}</Text>
        </div>
      )}
      <CellTable
        ticker={data.company}
        table={quarter?.table ?? shown}
        corner={table.columns[0] || unitOf(table.title)}
        newest={newest}
        rowHeading={statements.includes(table.name) && newest === 1 ? (index) => (
          <StatementHistory
            columns={ordered.columns}
            notes={ordered.notes}
            row={ordered.rows[level === 'trend' ? table.preview_rows[index] : index]}
          />
        ) : undefined}
        compact={quarter !== null}
        rowMarkers={rowMarkers}
        rowActions={rowActions}
      />
      <TableNotes data={data} level={level} />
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
    ordered,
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

function unitOf(title: string) {
  if (title.includes('millions of US dollars')) return '$ millions'
  if (title.includes('percent per year')) return '% per year'
  if (title.includes('percentages and ratios')) return '% and ratios'
  if (title.includes('(percent)')) return '%'
  return 'Figure'
}

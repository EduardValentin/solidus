import type { ReactNode } from 'react'

import type { TableData } from '../../api/panels.ts'
import { CellWords, DataTable } from '../../ui/DataTable.tsx'
import { withMinusSign } from '../../ui/format.ts'
import type { PanelProps } from '../registry.ts'
import { figureRow } from './figureRow.tsx'

type Props = Pick<PanelProps, 'rowMarkers' | 'rowActions'> & {
  ticker: string
  table: TableData
  corner: string
  newest?: number
  markOf?: (name: string) => ReactNode
  compact?: boolean
}

export function CellTable({ ticker, table, corner, newest = 1, markOf, compact, ...actions }: Props) {
  const periodType = ['quarterly_results', 'quarter_results'].includes(table.name) ? 'Q' : 'FY'
  const columns = table.columns.slice(1).map((column, index) => ({
    key: column + index,
    kind: table.name === 'insider_transactions' && index === 0 ? ('words' as const) : ('figure' as const),
    ...columnHeading(column, compact),
    fullLabel: column,
    latest: index + 1 === newest,
  }))
  return (
    <DataTable
      caption={table.title}
      unit={corner}
      columns={columns}
      rows={table.rows.map(({ figure, cells: [name, ...values] }, index) => ({
        key: String(index),
        ...figureRow(
          ticker,
          periodType,
          figure,
          name.text,
          actions,
          markOf ? (
            <span className="flex items-start">
              {markOf(name.text)}
              <span className="min-w-0">{name.text}</span>
            </span>
          ) : (
            name.text
          ),
        ),
        values: Object.fromEntries(
          values.map((cell, i) => [
            columns[i].key,
            cell.value === null && columns[i].kind !== 'words' ? (
              <CellWords>{withMinusSign(cell.text)}</CellWords>
            ) : (
              withMinusSign(cell.text)
            ),
          ]),
        ),
      }))}
    />
  )
}

function columnHeading(column: string, compact?: boolean) {
  const peer = /^([^,]+), year ended (.+) \(fiscal (\d{4})\)$/i.exec(column)
  if (peer) return { label: peer[1], detail: 'FY' + peer[3] }
  return { label: compact ? column.split(', ended ')[0] : column }
}

import type { ReactNode } from 'react'

import type { TableData } from '../../api/panels.ts'
import { DataTable } from '../../ui/DataTable.tsx'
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
  return (
    <DataTable
      caption={table.title}
      unit={corner}
      columns={table.columns.slice(1).map((column, index) => ({
        key: column + index,
        label: compact ? column.split(', ended ')[0] : column,
        fullLabel: column,
        latest: index + 1 === newest,
      }))}
      rows={table.rows.map(({ figure, cells: [name, ...values] }, index) => ({
        key: String(index),
        ...figureRow(
          ticker,
          periodType,
          figure,
          name.text,
          actions,
          <>
            {markOf?.(name.text)}
            {name.text}
          </>,
        ),
        values: values.map((cell) => withMinusSign(cell.text)),
      }))}
    />
  )
}

import type { ReactNode } from 'react'

import type { TableData } from '../../api/panels.ts'
import { CellWords, DataTable } from '../../ui/DataTable.tsx'
import { withMinusSign } from '../../ui/format.ts'
import { Text } from '../../ui/Text.tsx'
import type { PanelProps } from '../registry.ts'
import { figureRow } from './figureRow.tsx'

type Props = Pick<PanelProps, 'rowMarkers' | 'rowActions'> & {
  ticker: string
  table: TableData
  corner: string
  newest?: number
  markOf?: (name: string) => ReactNode
  rowHeading?: (index: number) => ReactNode
  compact?: boolean
}

export function CellTable({ ticker, table, corner, newest = 1, markOf, compact, rowHeading, ...actions }: Props) {
  const periodType = ['quarterly_results', 'quarter_results'].includes(table.name) ? 'Q' : 'FY'
  // A person's role is words: under the name, it leaves the first figures in sight on a phone.
  const described = table.name === 'insider_transactions'
  const firstFigure = described ? 2 : 1
  const columns = table.columns.slice(firstFigure).map((column, index) => ({
    key: column + index,
    ...columnHeading(column, compact),
    fullLabel: column,
    latest: index + 1 === newest,
  }))
  return (
    <DataTable
      caption={table.title}
      unit={corner}
      columns={columns}
      rows={table.rows.map(({ figure, cells }, index) => {
        const [name] = cells
        return {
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
            ) : described ? (
              <>
                {name.text}{' '}
                <span className="block">
                  <Text kind="quiet">{cells[1].text}</Text>
                </span>
              </>
            ) : (
              rowHeading?.(index) ?? name.text
            ),
          ),
          values: Object.fromEntries(
            cells
              .slice(firstFigure)
              .map((cell, i) => [
                columns[i].key,
                cell.value === null ? <CellWords>{withMinusSign(cell.text)}</CellWords> : withMinusSign(cell.text),
              ]),
          ),
        }
      })}
    />
  )
}

function columnHeading(column: string, compact?: boolean) {
  const peer = /^([^,]+), year ended (.+) \(fiscal (\d{4})\)$/i.exec(column)
  if (peer) return { label: peer[1], detail: 'FY' + peer[3] }
  return { label: compact ? column.split(', ended ')[0] : column }
}

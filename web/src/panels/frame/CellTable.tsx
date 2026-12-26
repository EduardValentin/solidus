import type { ReactNode } from 'react'

import type { TableData } from '../../api/panels.ts'
import { ExplainRow } from '../../features/explanations/ExplainRow.tsx'
import { withMinusSign } from '../../ui/format.ts'
import type { PanelProps } from '../registry.ts'
import { rowKey } from './rowKey.ts'
import { CELL, NEWEST, ROW_HEADING, ScrollRegion } from './tableParts.tsx'

const LONGEST_HEADING_ON_ONE_LINE = 14

/** A long heading, as a company and its year end, wraps so that the values beside it stay in view. */
const wrapped = (heading: string) =>
  heading.length > LONGEST_HEADING_ON_ONE_LINE ? 'min-w-number whitespace-normal align-bottom' : ''

const QUARTERLY_TABLES = ['quarterly_results', 'quarter_results']

type Props = Pick<PanelProps, 'rowMarkers' | 'rowActions'> & {
  ticker: string
  table: TableData
  corner: string
  newest?: number
  /** A mark drawn before a row's name, such as the swatch of its series. */
  markOf?: (name: string) => ReactNode
  /** Narrower cells on a phone, so that every column stays in view. */
  compact?: boolean
}

/** A table the service built, cell for cell; `corner` heads the column of row names, `newest` marks one. */
export function CellTable(props: Props) {
  const { ticker, table, corner, newest = 1, markOf, compact = false, rowMarkers, rowActions } = props
  const periodType = QUARTERLY_TABLES.includes(table.name) ? 'Q' : 'FY'
  const tight = compact ? 'max-tablet:px-4' : ''
  return (
    <ScrollRegion label={table.title}>
      <thead className="text-muted">
        <tr>
          {table.columns.map((column, index) => (
            <th
              key={column}
              scope="col"
              className={
                index === 0
                  ? `${ROW_HEADING} ${tight}`
                  : `${CELL} ${tight} font-label ${wrapped(column)} ${index === newest ? NEWEST : ''}`
              }
            >
              {index === 0 ? corner : column}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {table.rows.map(({ figure, cells: [name, ...values] }, place) => (
          <ExplainRow
            key={place}
            explained={figure && { ticker, figure, periodType }}
            label={name.text}
            heading={
              <>
                {markOf?.(name.text)}
                {name.text}
              </>
            }
            marker={figure && rowMarkers?.[rowKey(figure)]}
            action={figure && rowActions?.[rowKey(figure)]}
            headingClass={`${ROW_HEADING} ${tight}`}
            columns={table.columns.length}
          >
            {values.map((cell, index) => (
              <td key={index} className={`${CELL} ${tight} ${index + 1 === newest ? NEWEST : ''}`}>
                {withMinusSign(cell.text)}
              </td>
            ))}
          </ExplainRow>
        ))}
      </tbody>
    </ScrollRegion>
  )
}

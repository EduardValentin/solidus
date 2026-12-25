import type { TableData } from '../../api/panels.ts'
import { CELL, NEWEST, ROW_HEADING, ScrollRegion } from './tableParts.tsx'

type Props = { table: TableData; corner: string; newest?: number }

/** A table the service built, cell for cell; `corner` heads the column of row names, `newest` marks one. */
export function CellTable({ table, corner, newest = 1 }: Props) {
  return (
    <ScrollRegion label={table.title}>
      <thead className="text-muted">
        <tr>
          {table.columns.map((column, index) => (
            <th
              key={column}
              scope="col"
              className={index === 0 ? ROW_HEADING : `${CELL} font-label ${index === newest ? NEWEST : ''}`}
            >
              {index === 0 ? corner : column}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {table.rows.map((row, place) => (
          <tr key={place}>
            {row.cells.map((cell, index) =>
              index === 0 ? (
                <th key={index} scope="row" className={ROW_HEADING}>
                  {cell.text}
                </th>
              ) : (
                <td key={index} className={`${CELL} ${index === newest ? NEWEST : ''}`}>
                  {cell.text}
                </td>
              ),
            )}
          </tr>
        ))}
      </tbody>
    </ScrollRegion>
  )
}

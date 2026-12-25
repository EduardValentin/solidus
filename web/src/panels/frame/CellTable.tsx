import type { TableData } from '../../api/panels.ts'
import { CELL, NEWEST, ROW_HEADING, ScrollRegion } from './tableParts.tsx'

/** A table the service built, cell for cell; `corner` heads the column of row names. */
export function CellTable({ table, corner }: { table: TableData; corner: string }) {
  return (
    <ScrollRegion label={table.title}>
      <thead className="text-muted">
        <tr>
          {table.columns.map((column, index) => (
            <th
              key={column}
              scope="col"
              className={index === 0 ? ROW_HEADING : `${CELL} font-label ${index === 1 ? NEWEST : ''}`}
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
                <td key={index} className={`${CELL} ${index === 1 ? NEWEST : ''}`}>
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

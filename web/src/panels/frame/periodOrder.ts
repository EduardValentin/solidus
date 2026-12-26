import type { TableData } from '../../api/panels.ts'

const QUARTER_AFTER_THE_FOURTH = 5

/**
 * Where a column heading stands in time, or null when it names no period. A period reads `FY2026`,
 * `FY2026 Q4` or a date such as `31 May 2026`, with or without `Year ended ` in front or `, ended …`
 * behind (the service's rule in `panels/usecases/headline.py`).
 */
export function periodOrder(heading: string): number | null {
  const name = heading.split(', ended ')[0]
  const fiscal = /^FY(\d{4})(?: Q([1-4]))?$/.exec(name)
  if (fiscal) return Number(fiscal[1]) * 10 + Number(fiscal[2] ?? QUARTER_AFTER_THE_FOURTH)
  const date = /^(?:Year ended )?(\d{1,2} [A-Z][a-z]{2} \d{4})$/.exec(name)
  return date ? Date.parse(`${date[1]} UTC`) : null
}

const orderOfColumns = (table: TableData) => table.columns.slice(1).map(periodOrder)

export const isOverPeriods = (table: TableData) => {
  const order = orderOfColumns(table)
  return order.length > 0 && order.every((each) => each !== null)
}

/** The table with its latest period first after the row names; a table not over periods is left as it is. */
export function newestFirst(table: TableData): TableData {
  if (!isOverPeriods(table)) return table
  const order = orderOfColumns(table) as number[]
  const places = [0, ...order.map((_, index) => index + 1).sort((left, right) => order[right - 1] - order[left - 1])]
  return {
    ...table,
    columns: places.map((place) => table.columns[place]),
    rows: table.rows.map((row) => ({ ...row, cells: places.map((place) => row.cells[place]) })),
  }
}

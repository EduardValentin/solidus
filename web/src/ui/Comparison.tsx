import { cx } from 'class-variance-authority'
import type { ReactNode } from 'react'

type Column = { key: string; label: string; tone?: 'gain' | 'loss' }
type Props = {
  caption: string
  columns: Column[]
  /** The first row is the one compared above all, and is shown large. */
  rows: { label: string; values: ReactNode[] }[]
}

/** A few things side by side, one named row for each measure; it fits a phone without scrolling. */
export function Comparison({ caption, columns, rows }: Props) {
  return (
    <table className="w-full table-fixed text-control">
      <caption className="sr-only">{caption}</caption>
      <thead>
        <tr>
          <td className="w-[28%]" />
          {columns.map((column) => (
            <th key={column.key} scope="col" className="pb-1 text-right font-medium text-secondary">
              {column.label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row, index) => (
          <tr key={row.label} className={cx(index > 0 && 'border-t border-rule')}>
            <th scope="row" className="py-2 text-left font-normal text-secondary">
              {row.label}
            </th>
            {columns.map((column, place) => (
              <td
                key={column.key}
                className={cx(
                  'py-2 text-right wrap-anywhere',
                  index === 0 && 'text-heading font-semibold tracking-[-.025em] wide:text-section',
                  index === 0 && column.tone === 'gain' && 'text-gain',
                  index === 0 && column.tone === 'loss' && 'text-loss',
                )}
              >
                {row.values[place]}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

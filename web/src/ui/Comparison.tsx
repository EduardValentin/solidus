import { cx } from 'class-variance-authority'
import type { ReactNode } from 'react'

type Column = { key: string; label: ReactNode; selected?: boolean; tone?: 'gain' | 'loss' }
type Props = {
  caption: string
  columns: Column[]
  /** The first row is the one compared above all, and is shown large. */
  rows: { label: string; values: ReactNode[] }[]
}

/** A few things side by side, one named row for each measure; it fits a phone without scrolling. */
export function Comparison({ caption, columns, rows }: Props) {
  const interactive = columns.some((column) => column.selected !== undefined)
  const align = interactive ? 'text-center' : 'text-right'
  return (
    <table className={cx('w-full table-fixed text-control', interactive && 'scenario-comparison')}>
      <caption className="sr-only">{caption}</caption>
      <thead>
        <tr>
          <td className="w-[28%]" />
          {columns.map((column) => (
            <th key={column.key} scope="col" data-selected={column.selected || undefined} className={cx('pb-1 font-medium text-secondary', align)}>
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
                data-selected={column.selected || undefined}
                className={cx(
                  'py-2 wrap-anywhere',
                  align,
                  index === 0 && 'text-heading font-semibold wide:text-section',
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

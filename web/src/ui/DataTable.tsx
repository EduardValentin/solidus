import { cx } from 'class-variance-authority'
import type { ReactNode } from 'react'

type Column = { key: string; label: ReactNode; fullLabel?: string; latest?: boolean }
export type TableRow = {
  key: string
  label: ReactNode
  fullLabel?: string
  searchLabel?: string
  info?: ReactNode
  values: ReactNode[]
  id?: string
}
type Props = {
  caption: string
  unit: ReactNode
  columns: Column[]
  rows: (TableRow | { key: string; group: string })[]
  notes?: ReactNode
}

const numeric = 'min-w-[4.875rem] px-2 py-3 text-right whitespace-nowrap last:pr-4 @min-[30rem]:min-w-16'
const pinned = 'sticky left-0 z-10 w-(--pinned) min-w-(--pinned) max-w-(--pinned) border-r border-rule pl-4 text-left'
const latest = 'font-[550] text-accent'

export function DataTable({ caption, unit, columns, rows, notes }: Props) {
  return (
    <>
      <div
        role="region"
        aria-label={caption}
        // eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex -- keyboard scrolling
        tabIndex={0}
        className="@container max-h-[72dvh] scroll-pt-12 scroll-pl-(--pinned) overflow-auto rounded-b-panel [--pinned:min(10.25rem,44vw)] focus-visible:-outline-offset-2 medium:[--pinned:12rem]"
      >
        <table className="w-full border-separate border-spacing-0 pb-px text-caption @min-[34rem]:text-control">
          <caption className="sr-only">{caption}</caption>
          <thead className="text-secondary">
            <tr>
              <th scope="col" className={cx(pinned, 'top-0 z-30 bg-raised py-3 font-medium')}>
                {unit}
              </th>
              {columns.map((col) => (
                <th
                  key={col.key}
                  scope="col"
                  aria-label={col.fullLabel}
                  className={cx(numeric, 'sticky top-0 z-20 bg-raised font-medium', col.latest && latest)}
                >
                  {typeof col.label === 'string' && col.label.length > 12 ? (
                    <span className="inline-block min-w-24 max-w-36 whitespace-normal">{col.label}</span>
                  ) : (
                    col.label
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) =>
              'group' in row ? (
                <tr key={row.key}>
                  <th colSpan={columns.length + 1} className="bg-raised py-2 text-left font-semibold">
                    <span className="sticky left-4">{row.group}</span>
                  </th>
                </tr>
              ) : (
                <tr
                  key={row.key}
                  id={row.id}
                  className="group data-found:outline-2 data-found:-outline-offset-2 data-found:outline-accent"
                >
                  <th
                    scope="row"
                    data-label={row.searchLabel}
                    aria-label={row.fullLabel}
                    className={cx(pinned, 'border-b bg-surface font-medium group-hover:bg-hover')}
                  >
                    <div
                      className={
                        row.info
                          ? 'grid min-h-11 grid-cols-[1fr_2.75rem] items-center wide:grid-cols-[1fr_2.25rem] pointer-coarse:grid-cols-[1fr_2.75rem]'
                          : 'flex min-h-11 items-center pr-2'
                      }
                    >
                      <span className="min-w-0 py-1">{row.label}</span>
                      {row.info}
                    </div>
                  </th>
                  {columns.map((col, index) => (
                    <td
                      key={col.key}
                      className={cx(numeric, 'border-b border-rule group-hover:bg-hover', col.latest && latest)}
                    >
                      {typeof row.values[index] === 'string' && /[a-z]{3}/i.test(String(row.values[index])) ? (
                        <span className="inline-block max-w-36 whitespace-normal wrap-normal text-quiet">
                          {row.values[index]}
                        </span>
                      ) : (
                        (row.values[index] ?? <span className="text-quiet">—</span>)
                      )}
                    </td>
                  ))}
                </tr>
              ),
            )}
          </tbody>
        </table>
      </div>
      {notes && <div className="inset-panel text-caption text-secondary">{notes}</div>}
    </>
  )
}

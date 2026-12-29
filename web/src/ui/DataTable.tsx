import { ChartColumn } from 'lucide-react'
import { cx } from 'class-variance-authority'
import type { ReactNode } from 'react'

type Column<Key extends string> = {
  key: Key
  kind?: 'figure' | 'words'
  label: ReactNode
  detail?: ReactNode
  fullLabel?: string
  latest?: boolean
}
export type TableRow<Key extends string = string> = {
  key: string
  label: ReactNode
  fullLabel?: string
  searchLabel?: string
  info?: ReactNode
  values: Record<Key, ReactNode>
  id?: string
}
type Props<Key extends string> = {
  caption: string
  unit: ReactNode
  columns: readonly Column<Key>[]
  rows: (TableRow<NoInfer<Key>> | { key: string; group: string })[]
  notes?: ReactNode
  fit?: boolean
}

const regular = 'min-w-[4.875rem] px-2 py-3 whitespace-nowrap last:pr-4 @pinned:min-w-16'
const pinned = 'sticky left-0 z-10 w-(--pinned) min-w-(--pinned) max-w-(--pinned) border-rule pl-1 text-left'
const latest = 'font-strong text-accent'

/** A missing-value sentence in a column of figures. */
export function CellWords({ children }: { children: ReactNode }) {
  return <span className="inline-block max-w-36 whitespace-normal wrap-normal text-quiet">{children}</span>
}

export function DataTable<Key extends string>({ caption, unit, columns, rows, notes, fit }: Props<Key>) {
  const cell = (column: Column<Key>) =>
    cx(
      fit ? 'min-w-15 px-1 py-3 whitespace-nowrap last:pr-3 @pinned:px-2' : regular,
      column.kind === 'words' ? 'text-left' : 'text-right',
      column.latest && latest,
    )
  return (
    <>
      <div className="@container">
        <div
          role="region"
          aria-label={caption}
          // eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex -- keyboard scrolling
          tabIndex={0}
          className={cx(
            'max-h-[72dvh] scroll-pt-12 scroll-pl-(--pinned) overflow-auto focus-visible:-outline-offset-2 @pinned:[--pinned:clamp(12rem,34cqi,23rem)]',
            fit ? '[--pinned:min(8.5rem,37cqi)]' : '[--pinned:min(10.25rem,44vw)]',
          )}
        >
          <table className="w-full border-separate border-spacing-0 pb-px text-caption @table:text-control">
            <caption className="sr-only">{caption}</caption>
            <thead className="text-secondary">
              <tr>
                <th scope="col" className={cx(pinned, 'top-0 z-30 bg-surface py-3 font-medium')}>
                  {unit}
                </th>
                {columns.map((col) => (
                  <th
                    key={col.key}
                    scope="col"
                    aria-label={col.fullLabel}
                    data-latest={col.latest || undefined}
                    className={cx(cell(col), 'sticky top-0 z-20 bg-surface', !col.latest && 'font-medium')}
                  >
                    <span className="inline-block w-max max-w-36 whitespace-normal">{col.label}</span>
                    {col.detail && <span className="block text-caption font-normal text-quiet">{col.detail}</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) =>
                'group' in row ? (
                  <tr key={row.key}>
                    <th colSpan={columns.length + 1} className="bg-surface py-2 text-left font-semibold">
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
                      className={cx(
                        pinned,
                        'border-b bg-canvas font-medium group-last:border-b-0 group-hover:bg-hover',
                      )}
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
                    {columns.map((col) => (
                      <td
                        key={col.key}
                        data-latest={col.latest || undefined}
                        className={cx(cell(col), 'border-b border-rule group-last:border-b-0 group-hover:bg-hover')}
                      >
                        {row.values[col.key] == null ? (
                          <span className="text-quiet">—</span>
                        ) : col.kind === 'words' ? (
                          <span className="inline-block w-max max-w-[min(9rem,39cqi)] whitespace-normal wrap-normal">
                            {row.values[col.key]}
                          </span>
                        ) : (
                          row.values[col.key]
                        )}
                      </td>
                    ))}
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      </div>
      {notes && <div className="inset-panel text-caption text-secondary">{notes}</div>}
    </>
  )
}

export function HistoryButton({ title, onOpen }: { title: string; onOpen: () => void }) {
  return (
    <button
      type="button"
      aria-haspopup="dialog"
      title={'Chart of ' + title}
      className="hit inline-flex max-w-full items-center gap-2 text-left hover:text-accent focus-visible:text-accent"
      onClick={onOpen}
    >
      {title}
      <ChartColumn aria-hidden size={16} className="shrink-0 text-quiet group-hover:text-accent" />
    </button>
  )
}

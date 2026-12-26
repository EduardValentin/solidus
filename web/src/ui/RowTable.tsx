import { cx } from 'class-variance-authority'
import type { ReactNode } from 'react'
import { Link, type To } from 'react-router'

/** Where a cell goes when the list is too narrow for columns and each row stacks into two lines. */
type Place = 'lead' | 'title' | 'beside' | 'middle' | 'end' | 'below' | 'belowEnd' | 'none'

type Column<Key extends string, Slot extends Place = Place> = {
  key: Key
  head: string
  /** A head that only assistive technology reads, for a column of controls. */
  unseenHead?: boolean
  /** The column's share of the free width; without one the column is as wide as its content. */
  share?: number
  align?: 'end'
  stacked: Slot
  /** Shown beside the other columns only when there is room for all of them. */
  secondary?: boolean
  /** Heads the stacked rows. */
  stackedHead?: string
}

type Other<Key extends string> = Column<Key, Exclude<Place, 'lead' | 'title'>>
export type Columns<Key extends string> =
  | readonly [Column<Key, 'title'>, ...Other<Key>[]]
  | readonly [Column<Key, 'lead'>, Column<Key, 'title'>, ...Other<Key>[]]

export type Row<Key extends string> = {
  key: string
  cells: Record<Key, ReactNode>
  /** Where the whole row leads; the title cell names the link. */
  to?: To
  /** A full line under the cells, for what does not fit a column. */
  note?: ReactNode
}

const places: Record<Place, string> = {
  lead: 'col-start-1 row-start-1 self-center',
  title: 'col-start-2 row-start-1',
  beside: 'col-start-3 row-start-1 self-center',
  middle: 'col-start-4 row-start-1 self-center @max-middle:hidden',
  end: 'col-start-5 row-start-1 justify-self-end text-right',
  below: 'col-start-2 col-span-2 row-start-2 self-center',
  belowEnd: 'col-start-4 col-span-2 row-start-2 justify-self-end self-center @max-2xl:-my-2.5',
  none: '@max-2xl:hidden',
}

const placesWithoutLead: Partial<Record<Place, string>> = {
  title: 'col-start-1 col-span-2 row-start-1',
  below: 'col-start-1 col-span-3 row-start-2 self-center',
}

const inColumns = '@2xl:col-span-1 @2xl:col-start-auto @2xl:row-start-auto @2xl:self-center'

const template = <Key extends string>(columns: readonly Column<Key>[]) =>
  columns.map(({ share }) => (share ? `minmax(0,${share}fr)` : 'auto')).join(' ')

const stackedRow = 'grid grid-cols-[auto_auto_minmax(0,1fr)_auto_auto] gap-x-2 gap-y-1'
const columnRow = '@2xl:col-span-full @2xl:grid-cols-subgrid @2xl:gap-x-4 @2xl:px-5'

/**
 * Records whose values align in columns, and stack on a phone. It keeps a table's roles, which the grid layout
 * would otherwise drop, so they are spelled out.
 */
/* eslint-disable jsx-a11y-x/no-redundant-roles, jsx-a11y-x/no-interactive-element-to-noninteractive-role */
export function RowTable<Key extends string>({
  label,
  columns,
  rows,
  onFollow,
}: {
  label: string
  columns: Columns<Key>
  rows: Row<Key>[]
  onFollow?: (key: string) => void
}) {
  if (import.meta.env.DEV) {
    const places = columns.map((column) => column.stacked).filter((place) => place !== 'none')
    if (new Set(places).size !== places.length) throw new Error('Repeated stacked column in ' + label)
  }
  const hasLead = columns.some((column) => column.stacked === 'lead')
  const headsStacked = columns.some((column) => column.stackedHead)
  const place = (column: Column<Key>) =>
    cx(
      'min-w-0 text-left',
      (!hasLead && placesWithoutLead[column.stacked]) || places[column.stacked],
      inColumns,
      column.align === 'end' ? '@2xl:justify-self-end @2xl:text-right' : '@2xl:justify-self-start @2xl:text-left',
      column.secondary
        ? '@2xl:@max-4xl:hidden @4xl:block'
        : column.stacked === 'middle' || column.stacked === 'none'
          ? '@2xl:block'
          : undefined,
      column.stacked !== 'title' &&
        '[&_:is(button,a,input,select,textarea,summary)]:relative [&_:is(button,a,input,select,textarea,summary)]:z-10',
    )

  return (
    <div className="@container min-w-0">
      <table
        role="table"
        className="grid w-full overflow-hidden border-t border-rule @2xl:grid-cols-(--columns) @2xl:rounded-panel @2xl:border @2xl:bg-surface @4xl:grid-cols-(--all-columns)"
        style={
          {
            '--columns': template(columns.filter((column) => !column.secondary)),
            '--all-columns': template(columns),
          } as React.CSSProperties
        }
      >
        <caption className="sr-only">{label}</caption>
        <thead
          role="rowgroup"
          className={cx(
            'block text-caption text-secondary @2xl:col-span-full @2xl:grid @2xl:grid-cols-subgrid @2xl:bg-raised',
            !headsStacked && '@max-2xl:sr-only',
          )}
        >
          <tr role="row" className={cx(stackedRow, columnRow, 'py-2 @2xl:min-h-11')}>
            {columns.map((column) => (
              <th
                key={column.key}
                role="columnheader"
                scope="col"
                className={cx(
                  'font-medium whitespace-nowrap',
                  place(column),
                  !column.stackedHead && '@max-2xl:sr-only',
                )}
              >
                {column.stackedHead ? (
                  <>
                    <span className="@2xl:hidden">{column.stackedHead}</span>
                    <span className="@max-2xl:hidden">{column.head}</span>
                  </>
                ) : (
                  <span className={column.unseenHead ? 'sr-only' : undefined}>{column.head}</span>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup" className="block @2xl:col-span-full @2xl:grid @2xl:grid-cols-subgrid">
          {rows.map((row) => (
            <tr
              key={row.key}
              role="row"
              className={cx(
                stackedRow,
                columnRow,
                'relative min-h-16 content-center border-t border-rule py-2.5 text-control first:border-t-0 focus-within:bg-raised hover:bg-raised @2xl:first:border-t',
              )}
            >
              {columns.map((column) =>
                column.stacked === 'title' ? (
                  <th key={column.key} role="rowheader" scope="row" className={cx('font-normal', place(column))}>
                    {row.to ? (
                      <Link
                        to={row.to}
                        className="block after:absolute after:inset-0"
                        onClick={() => onFollow?.(row.key)}
                      >
                        {row.cells[column.key]}
                      </Link>
                    ) : (
                      row.cells[column.key]
                    )}
                  </th>
                ) : (
                  <td key={column.key} role="cell" className={place(column)}>
                    {row.cells[column.key]}
                  </td>
                ),
              )}
              {row.note && (
                <td
                  role="cell"
                  colSpan={columns.length}
                  className={cx(
                    'relative z-10 row-start-3 -col-end-1 min-w-0 @2xl:col-span-full @2xl:row-start-auto',
                    hasLead ? 'col-start-2' : 'col-start-1',
                  )}
                >
                  {row.note}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Content for the stacked rows only, such as a value whose own column is not shown there. */
export function WhenStacked({ children }: { children: ReactNode }) {
  return <span className="@2xl:hidden">{children}</span>
}

export function WhenColumns({ children }: { children: ReactNode }) {
  return <span className="@max-2xl:hidden">{children}</span>
}

import { cx } from 'class-variance-authority'
import type { ComponentProps, ReactNode } from 'react'
import { Link, type To } from 'react-router'

const inset = '[&>li]:px-4 medium:[&>li]:px-5 [&>li:last-child]:rounded-b-panel'
const frames = {
  panel: cx(inset, 'rounded-panel border border-rule bg-surface [&>li:first-child]:rounded-t-panel'),
  /** The body of a flush panel. */
  bare: cx(inset, 'border-t border-rule'),
  /** Inside something that already keeps its content off its edges. */
  plain: '',
}

/** Records one under another, a rule between them. Each child is an `li`, a `ListRow` for most. */
export function RecordList({
  frame = 'panel',
  className,
  ...props
}: ComponentProps<'ul'> & { frame?: keyof typeof frames }) {
  return <ul {...props} className={cx('[&>li+li]:border-t [&>li+li]:border-rule', frames[frame], className)} />
}

type ListRowProps = {
  density?: 'normal' | 'compact'
  leading?: ReactNode
  title: ReactNode
  detail?: ReactNode
  trailing?: ReactNode
  note?: ReactNode
} & ({ to: To; onChoose?: never } | { to?: never; onChoose?: () => void })

/** One record of a `RecordList`: who it is, and what can be done with it. */
export function ListRow({ density, leading, title, detail, to, onChoose, trailing, note }: ListRowProps) {
  const compact = density === 'compact'
  const identity = (
    <>
      <span className={cx('block font-strong', !compact && 'text-body')}>{title}</span>
      {detail && <span className="block text-caption text-secondary">{detail}</span>}
    </>
  )
  return (
    <li
      className={cx(
        'relative flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-control focus-within:bg-raised hover:bg-raised',
        compact ? 'min-h-10 py-2 pointer-coarse:min-h-11' : 'min-h-15 py-3',
      )}
    >
      {leading && <div className="relative z-10">{leading}</div>}
      <div className="min-w-[min(8rem,100%)] flex-1">
        {to ? (
          <Link to={to} className="after:absolute after:inset-0">
            {identity}
          </Link>
        ) : onChoose ? (
          <button type="button" className="w-full text-left after:absolute after:inset-0" onClick={onChoose}>
            {identity}
          </button>
        ) : (
          identity
        )}
      </div>
      {trailing && <div className="relative z-10">{trailing}</div>}
      {note && <div className="relative z-10 basis-full">{note}</div>}
    </li>
  )
}

import { cx } from 'class-variance-authority'
import type { ComponentProps } from 'react'

type Props = ComponentProps<'ul'> & {
  /** Without its own frame, for the body of a panel. */
  bare?: boolean
}

/** Records one under another, a rule between them. Each child is an `li`. */
export function RecordList({ bare, ...props }: Props) {
  return (
    <ul
      {...props}
      className={cx(
        '[&>li]:px-4 medium:[&>li]:px-5 [&>li+li]:border-t [&>li+li]:border-rule [&>li:last-child]:rounded-b-panel',
        bare ? 'border-t border-rule' : 'rounded-panel border border-rule bg-surface [&>li:first-child]:rounded-t-panel',
      )}
    />
  )
}

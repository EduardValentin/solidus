import { cx } from 'class-variance-authority'
import type { ReactNode } from 'react'

type Props = {
  title: ReactNode
  state: ReactNode
  /** An open `Disclosure` says the state again in its body, so its summary drops it. */
  restated?: boolean
}

/** A row's title with its state: under it on a phone, at the other end where there is room. */
export function TitleWithState({ title, state, restated }: Props) {
  return (
    <span className="grid min-w-0 justify-items-start gap-1 medium:flex medium:items-center medium:justify-between medium:gap-3">
      <span className="min-w-0">{title}</span>
      <span className={cx('flex flex-wrap items-center gap-x-3 gap-y-1', restated && 'group-open/disclosure:hidden')}>
        {state}
      </span>
    </span>
  )
}

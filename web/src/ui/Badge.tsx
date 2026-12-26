import type { ReactNode } from 'react'

const TONES = {
  fine: 'bg-positive text-fine',
  watch: 'bg-caution text-watch',
  concern: 'bg-negative text-concern',
  info: 'bg-neutral text-info',
}

export type Tone = keyof typeof TONES

type Props = {
  tone: Tone
  symbol: ReactNode
  /** Breaks into lines where there is no room for one. */
  wraps?: boolean
  children: ReactNode
}

export function Badge({ tone, symbol, wraps = false, children }: Props) {
  return (
    <span
      className={`inline-flex min-h-tag w-fit items-center gap-5 rounded-tag px-8 py-4 text-size-caption font-heading ${wraps ? 'whitespace-normal text-left' : 'whitespace-nowrap'} ${TONES[tone]}`}
    >
      <span aria-hidden="true">{symbol}</span>
      {children}
    </span>
  )
}

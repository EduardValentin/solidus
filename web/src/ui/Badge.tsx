import type { ReactNode } from 'react'

const TONES = {
  fine: 'bg-positive text-fine',
  watch: 'bg-caution text-watch',
  concern: 'bg-negative text-concern',
  info: 'bg-neutral text-info',
}

export type Tone = keyof typeof TONES

export function Badge({ tone, symbol, children }: { tone: Tone; symbol: ReactNode; children: ReactNode }) {
  return (
    <span
      className={`inline-flex min-h-tag w-fit items-center gap-5 whitespace-nowrap rounded-tag px-8 py-4 text-size-caption font-heading ${TONES[tone]}`}
    >
      <span aria-hidden="true">{symbol}</span>
      {children}
    </span>
  )
}

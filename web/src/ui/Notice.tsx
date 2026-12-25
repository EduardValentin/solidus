import type { HTMLAttributes } from 'react'

import type { Tone } from './Badge.tsx'

const TONES: Record<Tone, string> = {
  fine: 'text-fine',
  watch: 'text-watch',
  concern: 'text-concern',
  info: 'text-muted',
}

export function Notice({ tone = 'info', className = '', ...rest }: HTMLAttributes<HTMLDivElement> & { tone?: Tone }) {
  return <div className={`my-14 text-size-note ${TONES[tone]} ${className}`} {...rest} />
}

import { cx } from 'class-variance-authority'
import type { ReactNode } from 'react'

import { MiniBars } from './MiniBars.tsx'

export function Change({
  tone,
  children,
  basis,
}: {
  tone: 'gain' | 'loss' | 'neutral'
  children: ReactNode
  basis?: string
}) {
  return (
    <>
      <span className={{ gain: 'text-gain', loss: 'text-loss', neutral: 'text-secondary' }[tone]}>{children}</span>
      {basis && <span className="text-quiet"> · {basis}</span>}
    </>
  )
}

type Props = {
  label: string
  fullLabel?: string
  value: ReactNode
  comparison?: ReactNode
  trend?: (number | null)[]
  status?: ReactNode
  onOpen?: () => void
}

export function Stat({ label, fullLabel, value, comparison, trend, status, onOpen }: Props) {
  const Label = onOpen ? 'span' : 'dt'
  const Value = onOpen ? 'span' : 'dd'
  const body = (
    <>
      <Label className="col-span-full flex flex-wrap items-center justify-between gap-1 pb-1 text-control font-medium text-secondary">
        {fullLabel ? (
          <>
            <span aria-hidden>{label}</span>
            <span className="sr-only">{fullLabel}</span>
          </>
        ) : (
          label
        )}
        {status}
      </Label>{' '}
      <Value className="col-span-full flex flex-wrap items-center justify-between gap-2">
        {value == null ? (
          <span className="text-control text-warn">{onOpen ? 'Data gaps' : '—'}</span>
        ) : (
          <>
            <span className="text-section font-[550] tracking-[-.03em] @min-[14rem]:text-display">{value}</span>
            {trend && <MiniBars values={trend.slice(-5)} className="hidden w-11 @min-[9rem]:block @min-[14rem]:w-16" />}
          </>
        )}
      </Value>{' '}
      {value != null && comparison && <Value className="col-span-full text-caption text-quiet">{comparison}</Value>}
    </>
  )
  const style = '@container grid w-full min-w-0 content-start gap-1 bg-surface p-3 text-left medium:p-5'
  return onOpen ? (
    <button type="button" className={cx(style, 'hover:bg-raised focus-visible:-outline-offset-3')} onClick={onOpen}>
      {body}
    </button>
  ) : (
    <dl className={style}>{body}</dl>
  )
}

export function StatStrip({ children }: { children: ReactNode }) {
  return (
    <div className="@container overflow-hidden rounded-panel border border-rule">
      <div className="grid gap-px bg-rule @min-[20rem]:grid-cols-2 @min-[52rem]:grid-cols-4 [&>:only-child]:col-span-full @max-[52rem]:[&>:nth-child(3):last-child]:col-span-full @min-[52rem]:has-[>:nth-child(2):last-child]:grid-cols-2 @min-[52rem]:has-[>:nth-child(3):last-child]:grid-cols-3">
        {children}
      </div>
    </div>
  )
}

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
      <Value className="col-span-full flex min-h-7.5 flex-wrap items-center justify-between gap-2">
        {value == null ? (
          <span className="text-control text-warn">{onOpen ? 'Data gaps' : '—'}</span>
        ) : (
          <>
            <span className="text-heading font-semibold @stat:text-section">{value}</span>
            {trend && <MiniBars values={trend.slice(-5)} className="hidden w-11 @spark:block @stat:w-16" />}
          </>
        )}
      </Value>{' '}
      {(onOpen || comparison) && (
        <Value className="col-span-full min-h-4.5 text-caption text-quiet">{value != null && comparison}</Value>
      )}
    </>
  )
  const style = '@container grid w-full min-w-0 content-start gap-1 py-2 text-left'
  return onOpen ? (
    <button type="button" className={cx(style, 'hover:text-accent focus-visible:-outline-offset-3')} onClick={onOpen}>
      {body}
    </button>
  ) : (
    <dl className={style}>{body}</dl>
  )
}

export function StatPeriod({ period }: { period: string }) {
  const quarter = /^FY\d{2}(\d{2}) (Q\d)$/.exec(period)
  if (!quarter) return period
  return (
    <>
      <span className="@max-period:sr-only">{period}</span>
      <span aria-hidden className="@period:hidden">
        {quarter[2]} ’{quarter[1]}
      </span>
    </>
  )
}

export function StatSkeleton({ label, status }: Pick<Props, 'label' | 'status'>) {
  return (
    <Stat
      status={status}
      label={label}
      value={
        <span role="status" aria-busy="true" className="block h-5 w-20 rounded-inner bg-raised">
          <span className="sr-only">Loading</span>
        </span>
      }
      comparison={
        <span className="flex h-4.5 items-center">
          <span className="h-3 w-24 rounded-inner bg-raised" />
        </span>
      }
    />
  )
}

export function StatStrip({ children }: { children: ReactNode }) {
  return (
    <div className="@container border-y border-rule py-3 has-[>div>:only-child]:py-1">
      <div className="grid gap-4 medium:gap-8 @two-stats:grid-cols-2 @four-stats:grid-cols-4 [&>:only-child]:col-span-full @plot:[&>:only-child>button]:flex @plot:[&>:only-child>button]:items-center @plot:[&>:only-child>button]:gap-4 @plot:[&>:only-child>button>span]:pb-0 @max-four-stats:[&>:nth-child(3):last-child]:col-span-full @four-stats:has-[>:nth-child(2):last-child]:grid-cols-2 @four-stats:has-[>:nth-child(3):last-child]:grid-cols-3">
        {children}
      </div>
    </div>
  )
}

import { cx } from 'class-variance-authority'
import { CircleAlert, CircleDashed, Clock, Inbox, LoaderCircle, SearchX, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

/** `empty` has nothing yet; `unmatched` has records, none of which fit what was asked for. */
const icons = {
  empty: Inbox,
  unmatched: SearchX,
  loading: LoaderCircle,
  failure: CircleAlert,
  unavailable: CircleDashed,
  stale: Clock,
}

type Props = {
  kind: keyof typeof icons
  children: ReactNode
  action?: ReactNode
  /** In place of the kind's own icon, for what has one of its own. */
  icon?: LucideIcon
  /** On a surface of its own, when it is all there is under the heading. */
  framed?: boolean
}

export function State({ kind, children, action, icon, framed }: Props) {
  return (
    <div
      role={kind === 'failure' ? 'alert' : 'status'}
      aria-busy={kind === 'loading'}
      className={cx(
        'flex min-w-0 flex-col items-center gap-3 py-12 text-center text-control text-secondary',
        framed && 'rounded-panel border border-rule bg-surface px-4',
      )}
    >
      <Glyph kind={kind} icon={icon} />
      {framed ? <p className="text-heading font-semibold tracking-[-.025em] text-ink">{children}</p> : children}
      {action && <div className="flex max-w-full flex-wrap justify-center gap-3 [&>*]:justify-center">{action}</div>}
    </div>
  )
}

function Glyph({ kind, icon }: Pick<Props, 'kind' | 'icon'>) {
  const Icon = icon ?? icons[kind]
  return <Icon size={20} aria-hidden className={kind === 'loading' ? 'animate-spin text-accent' : undefined} />
}

export function Skeleton({ label, lines = 3 }: { label: string; lines?: number }) {
  return (
    <div aria-busy="true" role="status" className="grid gap-3 py-3">
      <span className="sr-only">{label}</span>
      {Array.from({ length: lines }, (_, index) => (
        <span key={index} className="h-4 rounded-inner bg-raised last:w-2/3" />
      ))}
    </div>
  )
}

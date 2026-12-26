import { CircleAlert, CircleDashed, Clock, LoaderCircle, SearchX } from 'lucide-react'
import type { ReactNode } from 'react'

const icons = { empty: SearchX, loading: LoaderCircle, failure: CircleAlert, unavailable: CircleDashed, stale: Clock }

export function State({
  kind,
  children,
  action,
}: {
  kind: keyof typeof icons
  children: ReactNode
  action?: ReactNode
}) {
  return (
    <div
      role={kind === 'failure' ? 'alert' : 'status'}
      aria-busy={kind === 'loading'}
      className="flex flex-col items-center gap-3 py-12 text-center text-control text-secondary"
    >
      <Glyph kind={kind} />
      {children}
      {action}
    </div>
  )
}

function Glyph({ kind }: { kind: keyof typeof icons }) {
  const Icon = icons[kind]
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

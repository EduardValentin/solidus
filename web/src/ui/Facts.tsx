import type { ReactNode } from 'react'

/** Named values, one under another, the values aligned at the end. */
export function Facts({ facts, stacked, inline }: { facts: [name: string, value: ReactNode][]; stacked?: boolean; inline?: boolean }) {
  if (inline) return (
    <dl className="flex flex-wrap gap-x-6 gap-y-1 text-caption tabular-nums">
      {facts.map(([name, value]) => (
        <div key={name} className="flex gap-2">
          <dt className="text-secondary">{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
  return (
    <dl className={stacked ? 'grid gap-3' : 'grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 text-control'}>
      {facts.map(([name, value]) => (
        <div key={name} className={stacked ? undefined : 'contents'}>
          <dt className={stacked ? 'text-control font-medium text-secondary' : 'text-secondary'}>{name}</dt>
          <dd className={stacked ? undefined : 'text-right'}>{value}</dd>
        </div>
      ))}
    </dl>
  )
}

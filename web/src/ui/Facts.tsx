import type { ReactNode } from 'react'

/** Named values, one under another, the values aligned at the end. */
export function Facts({ facts, stacked }: { facts: [name: string, value: ReactNode][]; stacked?: boolean }) {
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

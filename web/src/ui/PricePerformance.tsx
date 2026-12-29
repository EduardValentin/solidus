import { useEffect, useRef, useState } from 'react'

import type { Navigation } from './ChartWindow.tsx'
import { dayLabel } from './PricePlot.tsx'

const periods = [
  ['1d', '1 day'],
  ['5d', '5 days'],
  ['1m', '1 month'],
  ['3m', '3 months'],
  ['6m', '6 months'],
  ['ytd', 'Year to date'],
  ['1y', '1 year'],
  ['5y', '5 years'],
  ['10y', '10 years'],
  ['all', 'All time'],
]

const percent = new Intl.NumberFormat('en-US', {
  notation: 'compact',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  signDisplay: 'exceptZero',
})

type History = {
  days: string[]
  performance?: Record<string, { start: number; change_pct: number }>
}

export function PricePerformance({ history, view }: { history: History; view: Navigation }) {
  const { performance, days } = history
  const strip = useRef<HTMLDivElement>(null)
  const [picked, pick] = useState<string>()
  const matches = (key: string) => view.start + view.size === days.length && performance?.[key]?.start === view.start
  const active = picked && matches(picked) ? picked : matches('1y') ? '1y' : periods.find(([key]) => matches(key))?.[0]
  useEffect(() => {
    const row = strip.current
    const button = row?.querySelector<HTMLButtonElement>('[aria-pressed=true]')
    if (row && button && row.scrollWidth > row.clientWidth) {
      row.scrollLeft = button.offsetLeft - (row.clientWidth - button.offsetWidth) / 2
    }
  }, [active])
  if (!performance || !Object.keys(performance).length) return null
  return (
    <div ref={strip} role="group" aria-label="Price performance" className="relative flex gap-1 overflow-x-auto py-1 text-control">
      {periods.map(([key, label]) => {
        const period = performance[key]
        if (!period) return null
        const { start, change_pct: change } = period
        return (
          <button
            key={key}
            type="button"
            aria-pressed={key === active}
            title={dayLabel(days[start]) + ' – ' + dayLabel(days.at(-1)!)}
            className="grid min-w-max flex-1 justify-items-center whitespace-nowrap rounded-control px-2 py-2 text-secondary hover:bg-raised focus-visible:-outline-offset-2 aria-pressed:bg-tint aria-pressed:text-ink"
            onClick={() => {
              pick(key)
              view.change({ start, size: days.length - start })
            }}
          >
            {label}
            <span className={change < 0 ? 'text-loss' : change > 0 ? 'text-gain' : 'text-secondary'}>
              {percent.format(change)}%
            </span>
          </button>
        )
      })}
    </div>
  )
}

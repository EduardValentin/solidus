import { Maximize2 } from 'lucide-react'
import { useState } from 'react'

import type { PanelData, PanelSeries } from '../../api/panels.ts'
import { IconButton } from '../../ui/Button.tsx'
import { ChartFrame } from '../../ui/ChartFrame.tsx'
import { shortFigure } from '../../ui/format.ts'
import { Panel } from '../../ui/Panel.tsx'
import { Text } from '../../ui/Text.tsx'
import { ChartDialogs } from '../../panels/chart/chartDialogs.ts'
import { Line } from '../../panels/line/Line.tsx'

type Estimate = NonNullable<PanelData['valuations']>[number]
type Bridge = { title: string; caption: string; steps: Estimate['capital'] }

const dollars = (amount: number) => shortFigure(amount, 'USD')
const multiple = (value: number | null) => value === null ? '—' : value.toFixed(2) + '×'

export function Waterfall({ title, caption, steps }: Bridge) {
  const values = steps.flatMap(({ start, end }) => [start, end])
  const low = Math.min(0, ...values)
  const span = Math.max(0, ...values) - low || 1
  const position = (value: number) => (value - low) / span * 100 + '%'
  return (
    <Panel title={title} as="h3" inset="flush">
      <ChartFrame legend={<Text as="div" kind="note" className="my-2">{caption}</Text>}>
        <ol className="flex h-full flex-col text-caption tabular-nums">
          {steps.map(({ label, amount, subtotal, start, end }, index) => (
            <li key={label} className="flex min-h-0 flex-1 items-center gap-2">
              <span className={subtotal ? 'w-1/3 font-semibold' : 'w-1/3 text-secondary'}>{label}</span>
              <svg aria-hidden="true" className="h-full min-w-0 flex-1 overflow-visible">
                <line x1={position(0)} x2={position(0)} y2="100%" className="stroke-edge" />
                {index < steps.length - 1 && (
                  <line x1={position(end)} x2={position(end)} y1="50%" y2="150%" strokeDasharray="3 3" className="stroke-edge" />
                )}
                <rect x={position(Math.min(start, end))} y="25%" height="50%" rx="2"
                  width={Math.abs(amount) / span * 100 + '%'}
                  className={subtotal ? 'fill-series' : amount < 0 ? 'fill-loss' : 'fill-gain'} />
              </svg>
              <span className="w-16 text-right">{!subtotal && amount > 0 && '+'}{dollars(amount)}</span>
            </li>
          ))}
        </ol>
      </ChartFrame>
    </Panel>
  )
}

export function ValuationSummary({ estimate }: { estimate: Estimate }) {
  const { market_cap: cap, revenue, net_income: income, pe, ps } = estimate
  const scale = Math.max(cap, revenue ?? 0, income ?? 0)
  const amounts = [
    { label: 'Market cap', value: cap, color: 'text-accent' },
    { label: 'Revenue', value: revenue, color: 'text-blue' },
    { label: 'Net income', value: income, color: 'text-gain' },
  ]
  return (
    <Panel title="Valuation summary" as="h3" inset="flush">
      <ChartFrame legend={<Text as="div" kind="note" className="my-2">FY{estimate.year} · Estimates using the {estimate.close_date} close and annual report share count</Text>}>
        <div className="@container flex h-full items-center">
          <div className="flex w-full flex-col items-center gap-4 @actions:flex-row">
            <div className="relative size-36 @actions:size-44">
              <svg aria-hidden="true" viewBox="0 0 120 120" className="-rotate-90">
                {amounts.map(({ label, value, color }, i) => (
                  <g key={label} fill="none" strokeWidth="7">
                    <circle cx="60" cy="60" r={55 - i * 9} className="stroke-rule" />
                    {value !== null && value > 0 && (
                      <circle cx="60" cy="60" r={55 - i * 9} stroke="currentColor" className={color}
                        pathLength="100" strokeDasharray={value / scale * 100 + ' 100'} />
                    )}
                  </g>
                ))}
              </svg>
              <div aria-hidden="true" className="absolute inset-0 grid place-content-center text-center font-semibold">
                <Text kind="note">Market cap</Text>{dollars(cap)}
              </div>
            </div>
            <ul className="w-full flex-1 space-y-2 text-control tabular-nums">
              {amounts.map(({ label, value, color }) => (
                <li className="flex items-center gap-2" key={label}>
                  <span className={'size-2 rounded-full bg-current ' + color} />
                  {label}<span className="ml-auto">{value === null ? '—' : dollars(value)}</span>
                </li>
              ))}
              <li className="flex justify-between border-t border-rule pt-2">Price / earnings<strong>{multiple(pe)}</strong></li>
              <li className="flex justify-between">Price / sales<strong>{multiple(ps)}</strong></li>
            </ul>
          </div>
        </div>
      </ChartFrame>
    </Panel>
  )
}

export function ValuationRatios({ source }: { source: PanelData }) {
  const [actions, setActions] = useState<HTMLDivElement | null>(null)
  const [open, setOpen] = useState(false)
  const byYear = new Map(source.valuations?.map((row) => [row.year, row]))
  const periods = source.periods.filter((period) => period.fiscal_year >= source.valuations![0].year &&
    period.fiscal_year <= source.valuations!.at(-1)!.year)
  const series: PanelSeries[] = (['pe', 'ps'] as const).map((key) => ({
    key, label: key === 'pe' ? 'P/E' : 'P/S', unit: '×', axis: null, role: null, figure: null, missing: null,
    points: periods.map(({ fiscal_year }) => {
      const value = byYear.get(fiscal_year)?.[key] ?? null
      return { value, text: multiple(value), status: value === null ? 'missing' : 'computed' }
    }),
  }))
  const data = { ...source, panel_id: -source.panel_id, title: 'Valuation ratios', type: 'line',
    periods, series, gap: null, gap_notes: [], headline: null }
  return (
    <Panel title={data.title} as="h3" inset="flush" actions={
      <>
        <div className="flex gap-2" ref={setActions} />
        <IconButton icon={Maximize2} label="Expand valuation ratios" onClick={() => setOpen(true)} />
      </>
    }>
      <ChartDialogs value={{ actions, larger: open ? { onClose: () => setOpen(false) } : undefined }}>
        <Line level="trend" stacked={false} data={data} />
      </ChartDialogs>
    </Panel>
  )
}

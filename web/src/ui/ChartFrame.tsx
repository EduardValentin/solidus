import { cx } from 'class-variance-authority'
import { useRef, type ReactNode } from 'react'

import { Button } from './Button.tsx'

export type ChartSeries = {
  fullLabel?: string
  key: string
  label: string
  swatch: ReactNode
}

type LegendProps = {
  values?: ReadonlyMap<string, string>
  series: ChartSeries[]
  hidden: readonly string[]
  onChange: (hidden: string[]) => void
}

const legendLayout = 'grid grid-cols-2 gap-x-3 @legend:flex @legend:flex-wrap'
export function Legend({ series, hidden, onChange, values }: LegendProps) {
  const list = useRef<HTMLDivElement>(null)
  const visible = series.filter((item) => !hidden.includes(item.key))
  return (
    <div ref={list} className="@container">
      <div className={values ? 'grid' : legendLayout}>
        {series.map((item) => {
          const off = hidden.includes(item.key)
          const last = !off && visible.length === 1
          return (
            <button
              type="button"
              key={item.key}
              aria-label={item.fullLabel}
              aria-pressed={!off}
              aria-disabled={last || undefined}
              className={cx(
                'hit flex items-center gap-2 py-1 text-left text-secondary only:col-span-full hover:text-ink',
                values ? 'text-control' : 'text-caption',
                off && 'text-quiet line-through',
              )}
              onClick={() => {
                if (!last) onChange(off ? hidden.filter((key) => key !== item.key) : [...hidden, item.key])
              }}
            >
              {values ? <span className="grid w-5 shrink-0 place-items-center">{item.swatch}</span> : item.swatch}
              {item.label}
              {values?.has(item.key) && (
                <span data-series-value className="ml-auto max-w-1/2 shrink-0 text-right text-body font-semibold text-ink">
                  {values.get(item.key)}
                </span>
              )}
            </button>
          )
        })}
        {hidden.length > (values ? 1 : 0) && (
          <Button
            variant="plain"
            onClick={() => {
              onChange([])
              list.current?.querySelector('button')?.focus()
            }}
          >
            Show all
          </Button>
        )}
      </div>
    </div>
  )
}

export function ChartTooltip({ period, values }: { period: string; values: (ChartSeries & { value: ReactNode })[] }) {
  return (
    <div className="pointer-events-none w-fit max-w-full rounded-control border border-rule bg-raised p-3 text-caption shadow-floating">
      <strong className="font-semibold">{period}</strong>
      <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
        {values.map((item) => (
          <div key={item.key} className="contents">
            <dt className="flex items-center gap-2 text-secondary">
              {item.swatch}
              {item.label}
            </dt>
            <dd className="text-right font-medium">{item.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

type Props = {
  legend: ReactNode
  children: ReactNode
  compact?: boolean
  tableOpen?: boolean
  enlarged?: boolean
}

function plotHeight({ compact, enlarged, tableOpen }: Props) {
  if (compact) return enlarged ? 'h-[max(14rem,calc(100dvh-22rem))]' : 'h-[clamp(14rem,65vw,18rem)]'
  if (!enlarged) return 'h-80 @pair:h-[26rem]'
  return tableOpen ? 'h-[max(16rem,44dvh)] large:h-[max(16rem,calc(100dvh-14rem))]' : 'h-[max(16rem,calc(100dvh-14rem))]'
}

export function ChartFrame(props: Props) {
  const { legend, children, compact } = props
  return (
    <div className="chart-frame min-w-0">
      {!compact && legend}
      <div className="@container">
        <div className={cx('relative my-2 touch-pan-y touch-pinch-zoom', plotHeight(props))}>
          {children}
        </div>
      </div>
      {compact && legend}
    </div>
  )
}

export function PanelSkeleton({
  plot,
  rows,
  series,
  caption,
}: {
  plot: boolean
  rows: number
  series: number
  caption: boolean
}) {
  return (
    <div role="status" aria-busy="true">
      <span className="sr-only">Loading</span>
      {plot && (
        <ChartFrame
          legend={
            <div className="@container">
              <div className={legendLayout}>
                {Array.from({ length: Math.max(1, series) }, (_, index) => (
                  <div key={index} className="hit flex w-28 items-center">
                    <span className="h-3 w-24 rounded-inner bg-raised" />
                  </div>
                ))}
              </div>
            </div>
          }
        >
          <div className="h-full rounded-control bg-raised" />
        </ChartFrame>
      )}
      {rows > 0 && (
        <>
          {caption && (
            <div className="inset-panel pb-3">
              <span className="block h-4.5 w-36 rounded-inner bg-raised" />
            </div>
          )}
          <div className="@container pb-px">
            <div className="bg-raised py-3 text-caption @table:text-control">
              <div className="h-lh" />
            </div>
          </div>
          {Array.from({ length: rows }, (_, index) => (
            <div
              className="inset-panel flex h-11 box-content items-center justify-between border-rule not-last:border-b"
              key={index}
            >
              <span className="h-3 w-1/3 rounded-inner bg-raised" />
              <span className="h-3 w-1/6 rounded-inner bg-raised" />
              <span className="h-3 w-1/6 rounded-inner bg-raised" />
            </div>
          ))}
        </>
      )}
    </div>
  )
}

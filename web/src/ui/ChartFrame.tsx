import { cx } from 'class-variance-authority'
import { CalendarDays, ChevronDown } from 'lucide-react'
import { useRef, type ReactNode, type Ref } from 'react'

import { Button } from './Button.tsx'

export type ChartSeries = {
  fullLabel?: string
  key: string
  label: string
} & (
  | { swatch: ReactNode }
  | {
      color: 'series' | 'teal' | 'warn' | 'accent' | 'gain'
      mark: 'bar' | 'line' | 'dashed'
    }
)

const colors = { series: 'text-series', teal: 'text-teal', warn: 'text-warn', accent: 'text-accent', gain: 'text-gain' }

function Swatch({ series, hidden }: { series: ChartSeries; hidden?: boolean }) {
  if ('swatch' in series) return series.swatch
  return (
    <span
      aria-hidden
      className={cx(
        colors[series.color],
        'inline-block shrink-0',
        series.mark === 'bar' ? 'size-3 rounded-[2px] border' : 'w-5 border-t-2',
        series.mark === 'bar' && !hidden && 'bg-current',
        series.mark === 'dashed' && 'border-dashed',
      )}
    />
  )
}

type LegendProps = { series: ChartSeries[]; hidden: readonly string[]; onChange: (hidden: string[]) => void }

const legendLayout = 'grid grid-cols-2 gap-x-3 @min-[26rem]:flex @min-[26rem]:flex-wrap'
export function Legend({ series, hidden, onChange }: LegendProps) {
  const list = useRef<HTMLDivElement>(null)
  const visible = series.filter((item) => !hidden.includes(item.key))
  return (
    <div ref={list} className="@container">
      <div className={legendLayout}>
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
                'hit flex items-center gap-2 py-1 text-left text-caption text-secondary only:col-span-full hover:text-ink',
                off && 'text-quiet line-through',
              )}
              onClick={() => {
                if (!last) onChange(off ? hidden.filter((key) => key !== item.key) : [...hidden, item.key])
              }}
            >
              <Swatch series={item} hidden={off} />
              {item.label}
            </button>
          )
        })}
        {hidden.length > 0 && (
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
              <Swatch series={item} />
              {item.label}
            </dt>
            <dd className="text-right font-medium">{item.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

export function RangeTrigger({
  range,
  onOpen,
  ref,
}: {
  range: string
  onOpen: () => void
  ref?: Ref<HTMLButtonElement>
}) {
  return (
    <Button
      ref={ref}
      icon={CalendarDays}
      trailing={ChevronDown}
      variant="plain"
      aria-haspopup="dialog"
      aria-label={'Chart range ' + range}
      onClick={onOpen}
    >
      {range}
    </Button>
  )
}

type Props = {
  legend: ReactNode
  children: ReactNode
  range: ReactNode
  inspection: ReactNode
  notes?: ReactNode
  enlarged?: boolean
}

export function ChartFrame({ legend, children, range, inspection, notes, enlarged }: Props) {
  return (
    <div className="@container min-w-0">
      <div className="inset-panel">{legend}</div>
      <div
        className={cx(
          'relative mx-3 my-2 touch-pan-y touch-pinch-zoom',
          enlarged ? 'h-[min(46dvh,28.75rem)]' : 'h-59 @min-[28rem]:h-[17.875rem]',
        )}
      >
        {children}
      </div>
      <div
        className={cx(
          'flex flex-wrap items-center justify-between border-t border-rule px-2 py-2 @max-[23rem]:px-1 @max-[23rem]:[&_button]:px-2 @max-[21rem]:[&_button>span>svg:first-child]:hidden',
          notes && inspection && '@max-[28rem]:[&_button>span>svg:first-child]:hidden @max-[28rem]:[&_button]:px-1',
        )}
      >
        {range}
        <div className="flex items-center">
          {notes}
          {inspection}
        </div>
      </div>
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
          range={
            <div className="hit flex items-center px-3">
              <span className="h-3 w-36 rounded-inner bg-raised" />
            </div>
          }
          inspection={<span className="mx-3 h-3 w-16 rounded-inner bg-raised" />}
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
            <div className="bg-raised py-3 text-caption @min-[34rem]:text-control">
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

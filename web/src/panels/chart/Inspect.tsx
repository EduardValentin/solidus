import { useRef, useState, type KeyboardEvent, type MouseEvent, type PointerEvent, type ReactNode } from 'react'

import { withUnit } from '../../features/explanations/withUnit.ts'
import { missingWords, slotsOf } from './breaks.ts'
import { rangeWords } from './chartRange.ts'
import { InspectedPeriod } from './InspectedPeriod.tsx'
import type { Chart } from './useChart.ts'

const FARTHEST_TAP = 10

type Props = {
  title: string
  chart: Pick<Chart, 'shown' | 'drawn'>
  /** Whether a sideways drag on the plot changes the panel's level: it does on the page only. */
  dragsLevel: boolean
  className: string
  children: ReactNode
}

/** The plot, which shows and speaks the exact values of one period: under the mouse, tapped or by arrow keys. */
export function Inspect({ title, chart, dragsLevel, className, children }: Props) {
  const { periods } = chart.shown
  const range = rangeWords(periods)
  const missing = missingWords(periods)
  const last = periods.length - 1
  const plot = useRef<HTMLDivElement>(null)
  const pressedAt = useRef<{ x: number; y: number } | null>(null)
  const [chosen, setChosen] = useState<{ range: string; period: number; visible: boolean } | null>(null)

  const { period, visible } = chosen?.range === range ? chosen : { period: last, visible: false }
  const values = exactValues(chart, period)

  function show(next: number) {
    const within = Math.min(Math.max(next, 0), last)
    if (!visible || within !== period) setChosen({ range, period: within, visible: true })
  }

  const hide = () => setChosen(null)

  function showUnder(clientX: number) {
    const area = plot.current!.querySelector('[data-plot-area]')?.getBoundingClientRect()
    if (!area) return
    const slots = slotsOf(periods)
    const under = Math.floor(((clientX - area.left) / area.width) * slots.length)
    const slot = Math.min(Math.max(under, 0), slots.length - 1)
    show(slots[slot] ?? slots[slot + 1]!)
  }

  const isFarFromPress = ({ clientX, clientY }: MouseEvent) =>
    pressedAt.current !== null &&
    Math.hypot(clientX - pressedAt.current.x, clientY - pressedAt.current.y) > FARTHEST_TAP

  function onPointerMove(event: PointerEvent) {
    if (event.pointerType !== 'touch' && event.buttons === 0) showUnder(event.clientX)
    else if (visible && isFarFromPress(event)) hide()
  }

  function onClick(event: MouseEvent) {
    if (pressedAt.current && !isFarFromPress(event)) showUnder(event.clientX)
    pressedAt.current = null
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.altKey || event.ctrlKey || event.metaKey) return
    if (event.key === 'Escape' && visible) setChosen({ range, period, visible: false })
    else if (event.key === 'ArrowLeft' || event.key === 'ArrowDown') show(period - 1)
    else if (event.key === 'ArrowRight' || event.key === 'ArrowUp') show(period + 1)
    else if (event.key === 'Home') show(0)
    else if (event.key === 'End') show(last)
    else return
    event.preventDefault()
  }

  return (
    <div
      ref={plot}
      {...{ [dragsLevel ? 'data-chart' : 'data-plot']: true }}
      role="slider"
      tabIndex={0}
      aria-label={`Chart of ${title}, ${range}${missing && `, without ${missing}`}`}
      aria-valuemin={1}
      aria-valuemax={periods.length}
      aria-valuenow={period + 1}
      aria-valuetext={`${periods[period].label}: ${values.map(({ label, text }) => `${label} ${text}`).join('; ')}`}
      className={`relative min-w-0 ${className}`}
      onFocus={(event) => event.currentTarget.matches(':focus-visible') && show(last)}
      onBlur={hide}
      onKeyDown={onKeyDown}
      onPointerDown={({ clientX: x, clientY: y }) => (pressedAt.current = { x, y })}
      onPointerMove={onPointerMove}
      onPointerCancel={() => (pressedAt.current = null)}
      onPointerLeave={(event) => event.pointerType !== 'touch' && hide()}
      onClick={onClick}
    >
      <InspectedPeriod value={visible ? period : null}>{children}</InspectedPeriod>
      {visible && (
        <div
          data-exact-values
          aria-hidden="true"
          className={`pointer-events-none absolute top-0 z-10 max-w-[85%] rounded-control border border-edge bg-header p-12 text-size-note ${period > last / 2 ? 'left-0' : 'right-0'}`}
        >
          <p className="font-heading">{periods[period].label}</p>
          {values.map(({ key, label, text }) => (
            <p key={key} className="mt-4 flex justify-between gap-12">
              <span className="text-muted">{label}</span>
              <span className="text-right">{text}</span>
            </p>
          ))}
        </div>
      )}
    </div>
  )
}

/** What each series that is on has in a period, as the service writes it; words such as "not reported" take no unit. */
function exactValues({ shown, drawn }: Props['chart'], period: number) {
  return drawn.flatMap(({ key, seriesKey, label, unit }) => {
    const point = shown.series.find((each) => each.key === seriesKey)?.points[period]
    return point ? [{ key, label, text: point.value === null ? point.text : withUnit(point.text, unit) }] : []
  })
}

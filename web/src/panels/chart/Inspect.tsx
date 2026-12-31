import {
  useEffect,
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type MouseEvent,
  type PointerEvent,
  type ReactNode,
} from 'react'

import { useAxisPopup } from '../../ui/useAxisPopup.ts'
import { chartKeys } from '../../ui/ChartWindow.tsx'
import { ChartTooltip } from '../../ui/ChartFrame.tsx'
import { chartSeries } from './Legend.tsx'
import { withUnit } from '../../explanations/withUnit.ts'
import { missingWords, slotsOf } from './breaks.ts'
import { rangeWords } from './chartRange.ts'
import { InspectedPeriod } from './InspectedPeriod.tsx'
import type { Chart } from './useChart.ts'

const FARTHEST_TAP = 10

type Props = {
  title: string
  chart: Pick<Chart, 'shown' | 'drawn'>
  children: ReactNode
  frame?: (plot: ReactNode, period: number, visible: boolean) => ReactNode
}

/** The plot, which shows and speaks the exact values of one period: under the mouse, tapped or by arrow keys. */
export function Inspect({ title, chart, children, frame }: Props) {
  const keys = useId()
  const popup = useAxisPopup()
  const scrub = useRef(false)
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

  useEffect(() => {
    if (!visible) return
    const outside = (event: globalThis.PointerEvent) => {
      if (!plot.current?.contains(event.target as Node)) setChosen(null)
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [visible])

  function showUnder(clientX: number, toggle = false) {
    const area = plot.current!.querySelector('[data-plot-area]')?.getBoundingClientRect()
    if (!area) return
    const slots = slotsOf(periods)
    const under = Math.floor(((clientX - area.left) / area.width) * slots.length)
    const slot = Math.min(Math.max(under, 0), slots.length - 1)
    const next = slots[slot] ?? slots[slot + 1]!
    if (toggle && visible && next === period) hide()
    else show(next)
  }

  const isFarFromPress = ({ clientX, clientY }: MouseEvent) =>
    pressedAt.current !== null &&
    Math.hypot(clientX - pressedAt.current.x, clientY - pressedAt.current.y) > FARTHEST_TAP

  function onPointerMove(event: PointerEvent) {
    if (scrub.current || (event.pointerType !== 'touch' && event.buttons === 0)) showUnder(event.clientX)
    else if (visible && isFarFromPress(event)) hide()
  }

  function onClick(event: MouseEvent) {
    if (pressedAt.current && !isFarFromPress(event)) showUnder(event.clientX, true)
    pressedAt.current = null
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.altKey || event.ctrlKey || event.metaKey) return
    if (event.key === 'Escape' && visible) {
      event.stopPropagation()
      setChosen({ range, period, visible: false })
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowDown') show(period - 1)
    else if (event.key === 'ArrowRight' || event.key === 'ArrowUp') show(period + 1)
    else if (event.key === 'Home') show(0)
    else if (event.key === 'End') show(last)
    else return
    event.preventDefault()
  }

  const slider = (
    <div
      ref={plot}
      data-chart=""
      role="slider"
      tabIndex={0}
      aria-label={`Chart of ${title}, ${range}${missing && `, without ${missing}`}`}
      aria-describedby={keys}
      aria-valuemin={1}
      aria-valuemax={periods.length}
      aria-valuenow={period + 1}
      aria-valuetext={`${periods[period].label}: ${values.map(({ label, text }) => `${label} ${text}`).join('; ')}`}
      className="relative h-full min-w-0 cursor-ew-resize touch-pan-y select-none"
      onFocus={(event) => !pressedAt.current && event.currentTarget.matches(':focus-visible') && show(last)}
      onBlur={hide}
      onKeyDown={onKeyDown}
      onPointerDown={(event) => {
        pressedAt.current = { x: event.clientX, y: event.clientY }
        if (event.pointerType !== 'touch' || !event.isPrimary) return
        const axis = plot.current?.querySelector('[data-plot-area]')?.getBoundingClientRect().bottom
        if (axis === undefined || event.clientY < axis - 16) return
        event.stopPropagation()
        event.currentTarget.setPointerCapture?.(event.pointerId)
        scrub.current = true
        pressedAt.current = null
        showUnder(event.clientX)
      }}
      onPointerUp={() => (scrub.current = false)}
      onPointerMove={onPointerMove}
      onPointerCancel={() => {
        scrub.current = false
        pressedAt.current = null
        hide()
      }}
      onPointerLeave={(event) => event.pointerType !== 'touch' && hide()}
      onClick={onClick}
    >
      <span id={keys} className="sr-only">
        {chartKeys}
      </span>
      <InspectedPeriod value={visible ? period : null}>{children}</InspectedPeriod>
      <span className="sr-only" role="status">
        {visible && [periods[period].label, ...values.map((v) => v.label + ' ' + v.text)].join(', ')}
      </span>
      {visible && (
        <div
          ref={popup}
          data-exact-values
          aria-hidden="true"
          className={frame ? 'axis-badge' : 'axis-popup'}
        >
          {frame ? periods[period].label : <ChartTooltip period={periods[period].label} values={values} />}
        </div>
      )}
    </div>
  )
  return frame ? frame(slider, period, visible) : slider
}

/** What each series that is on has in a period, as the service writes it; words such as "not reported" take no unit. */
function exactValues({ shown, drawn }: Props['chart'], period: number) {
  return drawn.flatMap((entry) => {
    const { seriesKey, unit } = entry
    const point = shown.series.find((each) => each.key === seriesKey)?.points[period]
    if (!point) return []
    const text = point.value === null ? point.text : withUnit(point.text, unit)
    return [{ ...chartSeries({ ...entry, on: true }), text, value: text }]
  })
}

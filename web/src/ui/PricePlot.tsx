import { X } from 'lucide-react'
import { useId, useMemo, useState } from 'react'

import { useAxisPopup } from './useAxisPopup.ts'
import { IconButton } from './Button.tsx'
import { overlayLines, type Overlay } from './priceOverlays.ts'
import { chartKeys, ChartWindow, type Navigation } from './ChartWindow.tsx'
import { shortFigure } from './format.ts'

export const money = (value: number) => shortFigure(value, 'USD per share')
const colors = ['var(--color-gain)', 'var(--color-warn)', 'var(--color-loss)']
const date = new Intl.DateTimeFormat('en-GB', { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' })
export const dayLabel = (day: string) => date.format(new Date(day))

type Prices = { days: string[]; close: number[]; averages: Record<string, (number | null)[]> }
type Props = {
  history: Prices
  view: Navigation
  averages: string[]
  expanded: boolean
  stacked?: boolean
  overlays?: Overlay[]
  hidden?: string[]
  onHidden?: (keys: string[]) => void
  removeAverage?: (key: string) => void
  removeOverlay?: (index: number) => void
}

type Pane = { key: string; label: string; overlay?: number; bottom?: boolean; count?: number }

export function PricePlot(props: Props) {
  const [cursor, setCursor] = useState<number | null>(null)
  const { averages, overlays = [], hidden = [] } = props
  const shared = { ...props, cursor, setCursor }
  if (!props.stacked) return <PricePane {...shared} />

  const panes: Pane[] = [
    { key: 'price', label: 'Daily closing price' },
    ...averages.map((key) => ({ key, label: key + '-day moving average' })),
    ...overlays.map((item, overlay) => ({ key: item.key ?? item.label, label: item.label, overlay })),
  ]
  const visible = panes.filter((pane) => !hidden.includes(pane.key))
  return (
    <div
      className="flex min-h-[calc(100dvh-16rem)] flex-col divide-y divide-rule"
      onPointerLeave={(event) => event.pointerType !== 'touch' && setCursor(null)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget) || !event.relatedTarget?.matches('[role="slider"]')) {
          setCursor(null)
        }
      }}
    >
      {panes.map((pane) => (
        <div key={pane.key} className={hidden.includes(pane.key) ? undefined :
          (pane.key === 'price' ? 'flex grow-2 flex-col' : 'flex grow flex-col')}>
          <PricePane {...shared} pane={{ ...pane, bottom: pane === visible.at(-1), count: visible.length }} />
        </div>
      ))}
    </div>
  )
}

type PaneProps = Props & {
  pane?: Pane
  cursor: number | null
  setCursor: (cursor: number | null) => void
}

function PricePane({
  history, view, averages, expanded, overlays = [], removeOverlay, removeAverage, hidden = [], onHidden,
  pane, cursor, setCursor,
}: PaneProps) {
  const keys = useId()
  const popup = useAxisPopup()
  const gradient = useId()
  const { start, size } = view
  const end = start + size - 1
  const index = start + Math.round((cursor ?? 1) * (size - 1))
  const includes = (key: string) => !pane || pane.key === key
  const price = includes('price') && !hidden.includes('price')
  const active = averages.filter((key) => includes(key) && !hidden.includes(key))
  const lines = [price ? history.close : [], ...active.map((key) => history.averages[key])]
  const values = lines.flatMap((line) => line.slice(start, end + 1)).filter((v) => v !== null)
  const min = values.length ? Math.min(...values) : 0
  const max = values.length ? Math.max(...values) : 0
  const pad = (max - min) * 0.08 || Math.abs(min) * 0.01 || 1
  const span = max - min + 2 * pad
  const x = (i: number) => (size === 1 ? 50 : (100 * (i - start)) / (size - 1))
  const y = (v: number) => (100 * (max + pad - v)) / span
  const paths = lines.map((line) =>
    line
      .slice(start, end + 1)
      .map((value, i, shown) =>
        value === null ? '' : (i && shown[i - 1] !== null ? 'L' : 'M') + x(i + start) * 10 + ',' + y(value) * 4,
      )
      .join(''),
  )
  const stacked = !!pane
  const offset = pane?.overlay
  const layers = useMemo(() => overlayLines(
    !stacked ? overlays : offset === undefined ? [] : [overlays[offset]], history.days, start, end, hidden, offset,
  ), [stacked, offset, overlays, history.days, start, end, hidden])
  const visible = layers.paths.filter((line) => !line.off)
  const averageColor = (key: string) => colors[averages.indexOf(key)]
  const last = (pane?.count ?? (Number(price) + active.length + visible.length)) === 1
  const bottom = !pane || pane.bottom
  const reading = (line: typeof layers.paths[number], at: number) => {
    const point = line.visible.findLast((p) => p.at <= at)
    return point?.value == null ? line.status ?? '—' : shortFigure(point.value, line.unit)
  }
  const details = [
    dayLabel(history.days[index]),
    ...(price ? [money(history.close[index])] : []),
    ...active.map((key) => {
      const value = history.averages[key][index]
      return key + 'D ' + (value === null ? '—' : money(value))
    }),
  ]
  const legend = visible.map((line) => {
    const point = line.visible.findLast((p) => p.at <= index)
    return line.label + ' ' + reading(line, index) + (point?.period_end ? ' · ' + dayLabel(point.period_end) : '')
  })
  function control(key: string, label: string, color: string, dash?: string, value?: string, remove?: () => void) {
    const on = key === 'price' ? price : !hidden.includes(key)
    return (
      <div key={key} className={pane ? 'flex w-full items-center' : 'flex min-w-0 items-center'}>
        <button
          type="button"
          className={'hit flex min-w-0 items-center gap-2 text-left text-secondary hover:text-ink aria-[pressed=false]:text-quiet aria-[pressed=false]:line-through ' +
            (pane ? 'flex-1 text-control font-medium' : 'text-caption')}
          aria-pressed={on}
          aria-disabled={on && last}
          onClick={() => {
            if (on && last) return
            onHidden?.(on ? [...hidden, key] : hidden.filter((each) => each !== key))
          }}
        >
          <svg aria-hidden width="24" height="8" className="shrink-0">
            <path d="M0 4H24" stroke={on ? color : 'currentColor'} strokeWidth="2" strokeDasharray={dash} />
          </svg>
          <span>{label}</span>
          {on && value && <strong className={pane ? 'ml-auto shrink-0 font-semibold text-ink' : 'font-medium text-ink'}>{value}</strong>}
        </button>
        {remove && <IconButton label={'Remove ' + label} icon={X} onClick={remove} />}
      </div>
    )
  }
  const controls = (pane || averages.length > 0 || layers.paths.length > 0) && (
    <div className={pane ? 'flex' : 'mb-4 flex flex-wrap gap-x-4 tabular-nums'}>
      {includes('price') && control('price', 'Price', 'var(--color-accent)', undefined, pane && money(history.close[index]))}
      {averages.filter(includes).map((key) => {
        const value = history.averages[key][index]
        return control(key, key + '-day moving average', averageColor(key), '8 4',
          pane && (value === null ? '—' : money(value)), () => removeAverage?.(key))
      })}
      {layers.paths.map((line) => control(line.key ?? line.label, line.label, line.color, line.dash,
        reading(line, pane ? index : end), () => removeOverlay?.(line.index)))}
    </div>
  )
  if (pane && hidden.includes(pane.key)) return controls
  const height = pane
    ? (price ? 'h-36 grow' : 'h-20 grow')
    : expanded ? 'h-[max(16rem,calc(100dvh-22rem))]' : 'h-56 medium:h-80'
  const margins = pane ? (bottom ? 'mr-20 mb-10 ' : 'mr-20 mb-4 ') :
    'mb-10 ' + (values.length ? 'mr-16 ' : '') + (layers.axis ? (values.length ? 'medium:ml-16 ' : 'ml-16 ') : '')
  return (
    <>
      {controls}
      {layers.units > 1 && <p className="mb-4 text-caption text-secondary">Each indicator unit has its own scale.</p>}
      {!values.length && !layers.units && <p role="status">No data in range.</p>}
      <div className={'@container mt-3 ' + margins + height}>
        <ChartWindow view={view}>
          <div
            role="slider"
            aria-label={pane?.label ?? (price ? 'Daily closing price' : 'Indicators')}
            aria-describedby={keys}
            tabIndex={0}
            aria-valuemin={1}
            aria-valuemax={size}
            aria-valuenow={index - start + 1}
            aria-valuetext={[...details, ...legend].join(', ')}
            className="relative h-full cursor-crosshair text-caption tabular-nums"
            onKeyDown={(event) => {
              const next: Record<string, number> = {
                ArrowLeft: index - 1,
                ArrowDown: index - 1,
                ArrowRight: index + 1,
                ArrowUp: index + 1,
                Home: start,
                End: end,
              }
              if (event.key === 'Escape' && cursor !== null) {
                event.stopPropagation()
                setCursor(null)
              } else if (Object.hasOwn(next, event.key)) {
                event.preventDefault()
                setCursor((Math.max(start, Math.min(end, next[event.key])) - start) / Math.max(1, size - 1))
              }
            }}
            onPointerMove={(event) => {
              if (event.buttons) return setCursor(null)
              const box = event.currentTarget.getBoundingClientRect()
              setCursor(Math.max(0, Math.min(1, (event.clientX - box.left) / box.width)))
            }}
            onPointerDown={(event) => {
              const box = event.currentTarget.getBoundingClientRect()
              setCursor(Math.max(0, Math.min(1, (event.clientX - box.left) / box.width)))
            }}
            onPointerCancel={() => setCursor(null)}
            onPointerLeave={(event) => !pane && event.pointerType !== 'touch' && setCursor(null)}
            onBlur={() => !pane && setCursor(null)}
          >
            <span id={keys} className="sr-only">
              {chartKeys}
            </span>
            {(pane && !price ? [0, 50, 100] : [0, 25, 50, 75, 100]).map((tick) => (
              <div
                key={tick}
                className="absolute inset-x-0 border-t border-dashed border-rule"
                style={{ top: tick + '%' }}
              >
                {layers.axis && (
                  <span className={'absolute -translate-y-1/2 whitespace-nowrap text-secondary ' +
                    (pane ? 'left-full ml-2' : 'right-full mr-2 ' + (values.length ? 'hidden medium:block' : ''))}>
                    {shortFigure(layers.axis.top - layers.axis.span * tick / 100, layers.axis.unit)}
                  </span>
                )}
                {values.length > 0 && <span className="pointer-events-none absolute left-full ml-2 whitespace-nowrap -translate-y-1/2 text-quiet">
                  {money(max + pad - (span * tick) / 100)}
                </span>}
              </div>
            ))}
            <svg
              aria-hidden
              className="pointer-events-none absolute size-full overflow-visible"
              viewBox="0 0 1000 400"
              preserveAspectRatio="none"
            >
              <defs>
                <linearGradient id={gradient} x2="0" y2="1">
                  <stop stopColor="var(--color-series)" stopOpacity=".2" />
                  <stop offset="1" stopColor="var(--color-series)" stopOpacity="0" />
                </linearGradient>
              </defs>
              {price && size > 1 && <path d={paths[0] + 'L1000,400L0,400Z'} fill={'url(#' + gradient + ')'} />}
              {paths.map((path, i) => path && (
                <path
                  key={i}
                  d={path}
                  fill="none"
                  strokeDasharray={i ? '8 4' : undefined}
                  stroke={i ? averageColor(active[i - 1]) : 'var(--color-accent)'}
                  strokeWidth={i ? 1.5 : 2}
                  strokeLinejoin="round"
                  vectorEffect="non-scaling-stroke"
                />
              ))}
              {visible.map((line, i) => line.path && (
                <path key={i} data-indicator={line.label} d={line.path} stroke={line.color} strokeWidth={2}
                  strokeLinecap="round" strokeDasharray={line.dash} vectorEffect="non-scaling-stroke" fill="none" />
              ))}
            </svg>
            {cursor !== null && (
              <div
                data-inspected
                className="pointer-events-none absolute inset-y-0 border-l border-edge"
                style={{ left: x(index) + '%' }}
              />
            )}
            {active.map((key) => history.averages[key].slice(start, end + 1).map((value, i, shown) =>
              value !== null && shown[i - 1] == null && shown[i + 1] == null && (
                <span
                  key={key + '-' + i}
                  data-average={key}
                  className="pointer-events-none absolute size-2 -translate-1/2 rounded-full ring-2 ring-canvas"
                  style={{ left: x(start + i) + '%', top: y(value) + '%', backgroundColor: averageColor(key) }}
                />
              ),
            ))}
            {price && <span
              className="pointer-events-none absolute size-2 -translate-1/2 rounded-full bg-accent ring-2 ring-canvas"
              style={{ left: x(index) + '%', top: y(history.close[index]) + '%' }}
            />}
            {cursor !== null && !pane && (
              <div ref={popup} className="axis-popup grid rounded-control bg-raised p-2 text-control shadow-floating">
                {[...details, ...legend].map((text, i) => (
                  <span key={i} style={{ color: i >= details.length ? visible[i - details.length].color : averageColor(active[i - 1 - Number(price)]) }}>
                    {text}
                  </span>
                ))}
              </div>
            )}
            {bottom && pane && cursor !== null && (
              <div ref={popup} className="axis-badge">{details[0]}</div>
            )}
            {bottom && (!pane || cursor === null) && (
              <>
                {size >= 5 &&
                  [0.25, 0.5, 0.75].map((at) => (
                    <span
                      key={at}
                      className="absolute top-full mt-2 hidden -translate-x-1/2 whitespace-nowrap text-quiet @plot:block"
                      style={{ left: at * 100 + '%' }}
                    >
                      {dayLabel(history.days[start + Math.round(at * (size - 1))])}
                    </span>
                  ))}
                <span className="absolute top-full mt-2 whitespace-nowrap text-quiet">{dayLabel(history.days[start])}</span>
                {size > 1 && (
                  <span className="absolute top-full right-0 mt-2 whitespace-nowrap text-quiet">
                    {dayLabel(history.days[end])}
                  </span>
                )}
              </>
            )}
          </div>
        </ChartWindow>
      </div>
    </>
  )
}

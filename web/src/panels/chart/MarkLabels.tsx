import { DefaultZIndexes, usePlotArea, useXAxisScale, useYAxisScale, ZIndexLayer } from 'recharts'

import { barBoxes } from './barBoxes.ts'
import type { Drawn } from './drawn.ts'
import { alongLine, labelStep, overlap, placeLabels, type Box, type WantedLabel } from './placeLabels.ts'
import { isColumn, SHAPES } from './shapes.tsx'

const FROM_BAR = 10
const FROM_POINT = 15
const POINT = 5
const LEAST_BACKED_BAR = 16

type Label = WantedLabel & { key: string; color: string }

/** The values at the marks, placed together so that no two collide. */
export function MarkLabels({ periods, drawn, stacked }: { periods: string[]; drawn: Drawn[]; stacked: boolean }) {
  const area = usePlotArea()
  const across = useXAxisScale()
  const scales = { left: useYAxisScale('left'), right: useYAxisScale('right') }
  if (!area || !across) return null

  const slot = area.width / periods.length
  const x = (period: number) => across(periods[period], { position: 'middle' }) ?? 0
  const bars = drawn.filter(isColumn)
  const boxes = barBoxes(bars, stacked, { x, y: (value) => scales.left?.(value) ?? 0, slot })
  const allBars = boxes.flat().filter((box) => box !== null)
  const marked = drawn
    .filter((each) => !isColumn(each))
    .map(({ shape, side, values }) => ({
      joined: SHAPES[shape].joined,
      at: values.map((value, period) => (value === null ? null : { x: x(period), y: scales[side]?.(value) ?? 0 })),
    }))
  const points = marked.flatMap(({ at }) => at.flatMap((point) => (point ? [pointBox(point.x, point.y)] : [])))
  const lines = marked
    .filter(({ joined }) => joined)
    .flatMap(({ at }) => at.slice(1).flatMap((to, index) => (to && at[index] ? alongLine(at[index], to) : [])))
  const drawnLines = [...points, ...lines]

  const texts = drawn.flatMap(({ values, scale }) => values.filter((value) => value !== null).map(scale.label))
  const step = labelStep(texts, slot)
  const last = periods.length - 1

  const wanted = drawn.flatMap((each) =>
    each.values.flatMap((value, period): Label[] => {
      if (value === null || (last - period) % step !== 0) return []
      const latest = period === last
      const label = { key: `${each.key}-${period}`, text: each.scale.label(value), latest }
      if (!isColumn(each)) {
        const y = scales[each.side]?.(value) ?? 0
        const centres = [y - FROM_POINT, y + FROM_POINT]
        const clearOf = latest ? drawnLines : [...drawnLines, ...allBars]
        return [{ ...label, x: x(period), centres, asideOf: y, clearOf, color: each.mark.latest }]
      }
      const own = boxes[bars.indexOf(each)][period]!
      return [
        {
          ...label,
          x: (own.left + own.right) / 2,
          centres: stacked ? insideSegment(own) : besideBar(own, value < 0, latest),
          clearOf: stacked ? drawnLines : [...drawnLines, ...allBars.filter((box) => box !== own)],
          color: `var(--color-${stacked || latest ? 'ink' : 'secondary'})`,
        },
      ]
    }),
  )

  return (
    <ZIndexLayer zIndex={DefaultZIndexes.label}>
      {placeLabels(wanted, {
        left: area.x,
        right: area.x + area.width,
        top: 0,
        bottom: area.y + area.height,
      }).map((label) => (
        <MarkLabel key={label.key} label={label} backed={allBars.some((bar) => overlap(label.box, bar))} />
      ))}
    </ZIndexLayer>
  )
}

function MarkLabel({ label, backed }: { label: Label & { box: Box }; backed: boolean }) {
  const { box, text, color, latest } = label
  const halo = 'stroke-surface'
  return (
    <g>
      {backed && (
        <rect
          x={box.left}
          y={box.top}
          width={box.right - box.left}
          height={box.bottom - box.top}
          rx={4}
          className="fill-surface"
        />
      )}
      <text
        data-mark-label
        data-on-bar={backed || undefined}
        x={(box.left + box.right) / 2}
        y={(box.top + box.bottom) / 2}
        dy="0.35em"
        textAnchor="middle"
        paintOrder="stroke"
        strokeWidth={4}
        fill={color}
        data-latest={latest || undefined}
        className={`text-caption ${latest ? 'font-semibold' : 'font-medium'} ${backed ? '' : halo}`}
      >
        {text}
      </text>
    </g>
  )
}

const pointBox = (x: number, y: number): Box => ({
  left: x - POINT,
  right: x + POINT,
  top: y - POINT,
  bottom: y + POINT,
})

const isTall = (box: Box) => box.bottom - box.top >= LEAST_BACKED_BAR

const insideSegment = (box: Box) => (isTall(box) ? [(box.top + box.bottom) / 2] : [])

function besideBar(box: Box, negative: boolean, mayGoInside: boolean) {
  const outwards = negative ? 1 : -1
  const end = negative ? box.bottom : box.top
  const beyond = end + outwards * FROM_BAR
  const further = beyond + outwards * FROM_BAR * 2
  return mayGoInside && isTall(box) ? [beyond, end - outwards * FROM_BAR, further] : [beyond, further]
}

import { useId } from 'react'
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  usePlotArea,
  XAxis,
  YAxis,
  type BarShapeProps,
  type DotItemDotProps,
} from 'recharts'

import type { PanelData } from '../../api/panels.ts'
import { axisTick } from '../../ui/format.ts'
import { barSpacing } from './barBoxes.ts'
import { slotsOf, withBreaks } from './breaks.ts'
import { chartRows, type Drawn, type Side } from './drawn.ts'
import { Hatches, hatched } from './Hatches.tsx'
import { PeriodGuide } from './InspectedPeriod.tsx'
import { dashOf } from './marks.ts'
import { MarkLabels } from './MarkLabels.tsx'
import { labelStep } from './placeLabels.ts'
import { sliverScale } from './sliverScale.ts'

type Period = PanelData['periods'][number]
type Props = { periods: Period[]; drawn: Drawn[]; stacked?: boolean }

const PERIODS_THAT_FIT = 8
const QUARTER_TICK_OVERHANG = 22
const FIRST_SIZE = { width: 560, height: 270 }

/** What a chart of any type passes to Recharts. */
function chartProps({ stacked, ...shown }: Props) {
  const { periods, drawn } = withBreaks(shown.periods, shown.drawn)
  return {
    accessibilityLayer: false,
    margin: { top: 24, right: tickOverhang(periods, drawn), bottom: 0, left: 0 },
    data: chartRows(periods, drawn),
    ...barSpacing(drawn, stacked),
  }
}

/** Room beyond the last period for its year, which is wider than a narrow band; a right axis leaves room. */
function tickOverhang(periods: Period[], drawn: Drawn[]) {
  const crowded = periods.length > PERIODS_THAT_FIT && periods.some((each) => each.fiscal_quarter !== null)
  return crowded && drawn.every((each) => each.side === 'left') ? QUARTER_TICK_OVERHANG : 0
}

export function PlotArea(plot: Props) {
  return (
    <ResponsiveContainer width="100%" height="100%" initialDimension={FIRST_SIZE}>
      <ComposedChart {...chartProps(plot)} stackOffset="sign">
        <PlotContents {...plot} />
      </ComposedChart>
    </ResponsiveContainer>
  )
}

/** The guides, axes, marks and labels of a chart; a Recharts chart is its parent. */
function PlotContents({ stacked = false, ...shown }: Props) {
  const id = useId()
  const { periods, drawn, breaks } = withBreaks(shown.periods, shown.drawn)
  const right = drawn.filter((each) => each.side === 'right')
  const overBars = drawn.some((each) => each.shape === 'bar')
  const signed = drawn.some((each) => each.side === 'left' && each.values.some((value) => value !== null && value < 0))

  return (
    <>
      <Hatches id={id} drawn={drawn} />
      <CartesianGrid yAxisId="left" vertical={false} strokeDasharray="3 4" stroke="var(--color-rule)" />
      <PeriodGuide slots={slotsOf(shown.periods)} />
      <XAxis
        dataKey="period"
        scale="band"
        interval={0}
        axisLine={false}
        tickLine={false}
        height={26}
        tick={<PeriodTick periods={periods} breaks={breaks} />}
      />
      {valueAxis('left', drawn, stacked)}
      {right.length > 0 && valueAxis('right', drawn, stacked)}
      {signed && <ReferenceLine yAxisId="left" y={0} stroke="var(--color-quiet)" />}
      {drawn
        .filter((each) => each.shape === 'bar')
        .map((each) => (
          <Bar
            key={each.key}
            dataKey={each.key}
            yAxisId={each.side}
            stackId={stacked ? 'stack' : undefined}
            isAnimationActive={false}
            shape={(bar: BarShapeProps) => (
              <BarMark bar={bar} drawn={each} rounded={!stacked} last={periods.length - 1} hatches={id} />
            )}
          />
        ))}
      {drawn
        .filter((each) => each.shape !== 'bar')
        .flatMap((each) => [
          overBars &&
            lineOf(each, { key: `${each.key}-outline`, stroke: 'var(--color-surface)', strokeWidth: 6, dot: false }),
          lineOf(each, {
            key: each.key,
            stroke: each.shape === 'diamond' ? 'none' : each.mark.color,
            strokeWidth: 2.5,
            strokeDasharray: dashOf(each.mark),
            dot: (dot: DotItemDotProps) => (
              <PointMark key={dot.index} dot={dot} drawn={each} latest={dot.index === periods.length - 1} />
            ),
          }),
        ])}
      <MarkLabels periods={periods.map((period) => period.label)} drawn={drawn} stacked={stacked} />
    </>
  )
}

function valueAxis(side: Side, drawn: Drawn[], stacked: boolean) {
  const own = drawn.filter((each) => each.side === side)
  const unit = own[0]?.unit ?? ''
  const values = own.flatMap((each) => each.values.filter((value) => value !== null))
  const bars = own.some((each) => each.shape === 'bar')
  const lowest = Math.min(...values) < 0 ? 'auto' : 0
  const highest = Math.max(...values) > 0 ? 'auto' : 0
  const flatOrEmpty = values.every((value) => value === 0)
  const sliver = bars ? sliverScale(own, stacked) : null
  const color = side === 'right' && own.length === 1 ? own[0].mark.latest : 'var(--color-quiet)'

  return (
    <YAxis
      key={side}
      yAxisId={side}
      orientation={side}
      width="auto"
      domain={flatOrEmpty ? [0, 1] : (sliver?.domain ?? (bars ? [lowest, highest] : ['auto', 'auto']))}
      allowDataOverflow={flatOrEmpty}
      ticks={flatOrEmpty ? [0] : sliver?.ticks}
      allowDecimals={unit !== 'percent'}
      axisLine={false}
      tickLine={false}
      tickFormatter={(value: number) => axisTick(value, unit, true)}
      tick={{ fill: color, className: 'text-caption font-medium' }}
    />
  )
}

function lineOf(drawn: Drawn, { key, ...look }: { key: string } & Partial<React.ComponentProps<typeof Line>>) {
  return (
    <Line
      key={key}
      dataKey={drawn.key}
      yAxisId={drawn.side}
      type="linear"
      connectNulls={false}
      isAnimationActive={false}
      activeDot={false}
      {...look}
    />
  )
}

type BarMarkProps = { bar: BarShapeProps; drawn: Drawn; rounded: boolean; last: number; hatches: string }

function BarMark({ bar, drawn, rounded, last, hatches }: BarMarkProps) {
  const { x, y, width, height, originalDataIndex: period } = bar
  if (drawn.values[period] === null) return null
  const latest = period === last
  return (
    <rect
      data-mark="bar"
      x={x}
      y={Math.min(y, y + height)}
      width={width}
      height={Math.abs(height)}
      rx={rounded ? 4 : 0}
      fill={hatched(hatches, drawn, latest)}
    />
  )
}

function PointMark({ dot, drawn, latest }: { dot: DotItemDotProps; drawn: Drawn; latest: boolean }) {
  const { cx, cy, index } = dot
  if (cx == null || cy == null || drawn.values[index] === null) return null
  if (drawn.shape === 'diamond') {
    return <path data-mark="diamond" d={`M${cx} ${cy - 7}l7 7-7 7-7-7Z`} fill={drawn.mark.latest} />
  }
  return (
    <circle
      data-mark="point"
      cx={cx}
      cy={cy}
      r={latest ? 4.7 : 3.5}
      strokeWidth={1.5}
      fill={drawn.mark.latest}
      className="stroke-surface"
    />
  )
}

type TickProps = { periods: Period[]; breaks: boolean[]; x?: number | string; y?: number | string; index?: number }

function PeriodTick({ periods, breaks, x = 0, y = 0, index = 0 }: TickProps) {
  const area = usePlotArea()
  const words = periods.map(shortPeriod)
  const last = periods.length - 1
  if (breaks[index]) {
    const slashes = `M${Number(x) - 6} ${Number(y) + 10}l5 -10M${Number(x) + 1} ${Number(y) + 10}l5 -10`
    return <path data-axis-break d={slashes} fill="none" stroke="var(--color-quiet)" strokeWidth={1.5} />
  }
  if (!area || (last - index) % labelStep(words, area.width / periods.length) !== 0) return null
  return (
    <text
      data-period-tick
      x={x}
      y={y}
      dy="1.25em"
      textAnchor="middle"
      className={`text-caption ${index === last ? 'fill-ink font-semibold' : 'fill-quiet font-medium'}`}
    >
      {words[index]}
    </text>
  )
}

function shortPeriod({ fiscal_year, fiscal_quarter }: Period) {
  const year = `’${String(fiscal_year).slice(-2)}`
  return fiscal_quarter === null ? year : `Q${fiscal_quarter} ${year}`
}

import { useContext, useId } from 'react'
import { CartesianGrid, ComposedChart, ReferenceLine, ResponsiveContainer, usePlotArea, XAxis, YAxis } from 'recharts'

import type { PanelData } from '../../api/panels.ts'
import { axisTick } from '../../ui/format.ts'
import { barSpacing } from './barBoxes.ts'
import { slotsOf, withBreaks } from './breaks.ts'
import { chartRows, type Drawn, type Side } from './drawn.ts'
import { Hatches } from './Hatches.tsx'
import { InspectedPeriod, PeriodGuide } from './InspectedPeriod.tsx'
import { MarkLabels } from './MarkLabels.tsx'
import { labelStep } from './placeLabels.ts'
import { isColumn, SHAPES } from './shapes.tsx'
import { sliverScale } from './sliverScale.ts'

type Period = PanelData['periods'][number]
/** What a chart's plot is given: the periods of the range and the series that are on. */
type PlotProps = { periods: Period[]; drawn: Drawn[]; stacked?: boolean; compact?: boolean }

const PERIODS_THAT_FIT = 8
const QUARTER_TICK_OVERHANG = 22
const FIRST_SIZE = { width: 560, height: 270 }

/** What a chart of any type passes to Recharts. */
function chartProps({ stacked, compact, ...shown }: PlotProps) {
  const { periods, drawn } = withBreaks(shown.periods, shown.drawn)
  return {
    accessibilityLayer: false,
    margin: { top: compact ? 14 : 24, right: tickOverhang(periods, drawn), bottom: 0, left: 0 },
    data: chartRows(periods, drawn),
    ...barSpacing(drawn, stacked),
  }
}

/** Room beyond the last period for its year, which is wider than a narrow band; a right axis leaves room. */
function tickOverhang(periods: Period[], drawn: Drawn[]) {
  const crowded = periods.length > PERIODS_THAT_FIT && periods.some((each) => each.fiscal_quarter !== null)
  return crowded && drawn.every((each) => each.side === 'left') ? QUARTER_TICK_OVERHANG : 0
}

export function PlotArea(plot: PlotProps) {
  return (
    <ResponsiveContainer width="100%" height="100%" initialDimension={FIRST_SIZE}>
      <ComposedChart {...chartProps(plot)} stackOffset="sign">
        <PlotContents {...plot} />
      </ComposedChart>
    </ResponsiveContainer>
  )
}

/** The guides, axes, marks and labels of a chart; a Recharts chart is its parent. */
function PlotContents({ stacked = false, compact, ...shown }: PlotProps) {
  const id = useId()
  const { periods, drawn, breaks } = withBreaks(shown.periods, shown.drawn)
  const right = drawn.filter((each) => each.side === 'right')
  const columns = drawn.filter(isColumn)
  const slots = slotsOf(shown.periods)
  const inspected = useContext(InspectedPeriod)
  const highlight = compact && inspected !== null ? slots.indexOf(inspected) : periods.length - 1
  const marks = { stacked, last: highlight, hatches: id, overColumns: columns.length > 0 }
  const signed = drawn.some((each) => each.side === 'left' && each.values.some((value) => value !== null && value < 0))

  return (
    <>
      <Hatches id={id} drawn={columns} />
      <CartesianGrid yAxisId="left" vertical={false} strokeDasharray={compact ? undefined : '3 4'} stroke="var(--color-rule)" />
      <PeriodGuide slots={slots} shade={compact} />
      <XAxis
        dataKey="period"
        scale="band"
        interval={0}
        axisLine={false}
        tickLine={false}
        height={26}
        tick={<PeriodTick highlight={highlight} inspecting={compact && inspected !== null} compact={compact} periods={periods} breaks={breaks} />}
      />
      {valueAxis('left', drawn, stacked)}
      {right.length > 0 && valueAxis('right', drawn, stacked)}
      {signed && <ReferenceLine yAxisId="left" y={0} stroke="var(--color-quiet)" />}
      {[...columns, ...drawn.filter((each) => !isColumn(each))].map((each) => SHAPES[each.shape].marks(each, marks))}
      {!compact && <MarkLabels periods={periods.map((period) => period.label)} drawn={drawn} stacked={stacked} />}
    </>
  )
}

function valueAxis(side: Side, drawn: Drawn[], stacked: boolean) {
  const own = drawn.filter((each) => each.side === side)
  const unit = own[0]?.unit ?? ''
  const values = own.flatMap((each) => each.values.filter((value) => value !== null))
  const bars = own.some((each) => SHAPES[each.shape].fromZero)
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

type TickProps = {
  highlight: number
  inspecting?: boolean
  compact?: boolean
  periods: Period[]
  breaks: boolean[]
  x?: number | string
  y?: number | string
  index?: number
}

function PeriodTick({ highlight, inspecting, compact, periods, breaks, x = 0, y = 0, index = 0 }: TickProps) {
  const area = usePlotArea()
  const fullYears = compact && area && area.width / periods.length >= 38
  const words = periods.map((period) =>
    fullYears && period.fiscal_quarter === null ? String(period.fiscal_year) : shortPeriod(period),
  )
  const last = periods.length - 1
  if (inspecting && area) {
    const clearance = periods[highlight].fiscal_quarter === null ? 52 : 74
    if (Math.abs(index - highlight) * area.width / periods.length < clearance) return null
  }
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
      className={`text-caption ${index === highlight ? 'fill-ink font-semibold' : 'fill-quiet font-medium'}`}
    >
      {words[index]}
    </text>
  )
}

function shortPeriod({ fiscal_year, fiscal_quarter }: Period) {
  const year = `’${String(fiscal_year).slice(-2)}`
  return fiscal_quarter === null ? year : `Q${fiscal_quarter} ${year}`
}

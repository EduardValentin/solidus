import type { ReactNode } from 'react'
import { Bar, Line, type BarShapeProps, type DotItemDotProps, type LineProps } from 'recharts'

import type { Drawn, Shape } from './drawn.ts'
import { Hatches, hatched } from './Hatches.tsx'
import { dashOf } from './marks.ts'

/** What a shape's marks need to know of the chart around them. */
export type MarkContext = { stacked: boolean; last: number; hatches: string; overColumns: boolean }

export type ShapeRecord = Anchored & {
  /** Whether its points are joined, so that labels keep clear of what joins them. */
  joined: boolean
  /** Whether its value axis starts at zero. */
  fromZero: boolean
  /** Its mark in the legend, emptied to the outline while the series is off. */
  swatch: (drawn: Drawn, look: { on: boolean; hatches: string }) => ReactNode
}

/**
 * Where a shape's value is written: beside a column, which stands next to the other columns, or at a point.
 * Only a column is told of stacking, since a point's value is written at its own height.
 */
type Anchored =
  { anchor: 'column'; marks: Marks<MarkContext> } | { anchor: 'point'; marks: Marks<Omit<MarkContext, 'stacked'>> }

/** A shape's marks, as children of the Recharts chart. */
type Marks<Chart> = (drawn: Drawn, chart: Chart) => ReactNode

const EMPTIED = { fill: 'none', stroke: 'currentColor' }

export const SHAPES: Record<Shape, ShapeRecord> = {
  bar: {
    anchor: 'column',
    joined: false,
    fromZero: true,
    marks: (drawn, { stacked, last, hatches }) => (
      <Bar
        key={drawn.key}
        dataKey={drawn.key}
        yAxisId={drawn.side}
        stackId={stacked ? 'stack' : undefined}
        isAnimationActive={false}
        shape={(bar: BarShapeProps) => (
          <BarMark bar={bar} drawn={drawn} rounded={!stacked} last={last} hatches={hatches} />
        )}
      />
    ),
    swatch: (drawn, { on, hatches }) => (
      <SquareSwatch>
        <Hatches id={hatches} drawn={[drawn]} />
        <rect
          x={0.5}
          y={0.5}
          width={9}
          height={9}
          rx={2}
          {...(on ? { fill: hatched(hatches, drawn, true) } : EMPTIED)}
        />
      </SquareSwatch>
    ),
  },
  line: {
    anchor: 'point',
    joined: true,
    fromZero: false,
    marks: (drawn, { last, overColumns }) => [
      overColumns &&
        lineOf(drawn, { key: `${drawn.key}-outline`, stroke: 'var(--color-surface)', strokeWidth: 6, dot: false }),
      lineOf(drawn, {
        key: drawn.key,
        stroke: drawn.mark.color,
        strokeWidth: 2.5,
        strokeDasharray: dashOf(drawn.mark),
        dot: (dot: DotItemDotProps) => (
          <Point key={dot.index} dot={dot} drawn={drawn}>
            {(cx, cy) => (
              <circle
                data-mark="point"
                cx={cx}
                cy={cy}
                r={dot.index === last ? 4.7 : 3.5}
                strokeWidth={1.5}
                fill={drawn.mark.latest}
                className="stroke-surface"
              />
            )}
          </Point>
        ),
      }),
    ],
    swatch: (drawn, { on }) => (
      <svg aria-hidden="true" viewBox="0 0 18 10" className="w-5 shrink-0">
        {on ? (
          <path d="M0 5h18" stroke={drawn.mark.latest} strokeWidth={3} strokeDasharray={dashOf(drawn.mark)} />
        ) : (
          <rect x={0.5} y={3} width={17} height={4} {...EMPTIED} />
        )}
      </svg>
    ),
  },
  diamond: {
    anchor: 'point',
    joined: false,
    fromZero: false,
    marks: (drawn) =>
      lineOf(drawn, {
        key: drawn.key,
        stroke: 'none',
        dot: (dot: DotItemDotProps) => (
          <Point key={dot.index} dot={dot} drawn={drawn}>
            {(cx, cy) => <path data-mark="diamond" d={`M${cx} ${cy - 7}l7 7-7 7-7-7Z`} fill={drawn.mark.latest} />}
          </Point>
        ),
      }),
    swatch: (drawn, { on }) => (
      <SquareSwatch>
        <path d="M5 .7L9.3 5 5 9.3.7 5Z" {...(on ? { fill: drawn.mark.latest } : EMPTIED)} />
      </SquareSwatch>
    ),
  },
}

export const isColumn = (drawn: Drawn) => SHAPES[drawn.shape].anchor === 'column'

function lineOf(drawn: Drawn, { key, ...look }: { key: string } & Partial<LineProps>) {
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

type PointProps = { dot: DotItemDotProps; drawn: Drawn; children: (cx: number, cy: number) => ReactNode }

/** A mark at a point of a series, and none where the series has no value. */
function Point({ dot, drawn, children }: PointProps) {
  const { cx, cy, index } = dot
  if (cx == null || cy == null || drawn.values[index] === null) return null
  return children(cx, cy)
}

function SquareSwatch({ children }: { children: ReactNode }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 10 10" className="w-3 shrink-0">
      {children}
    </svg>
  )
}

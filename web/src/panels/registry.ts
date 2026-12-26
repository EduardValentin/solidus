import type { JSX, ReactNode } from 'react'

import type { PanelData } from '../api/panels.ts'
import { AssumptionActual } from './assumption-actual/AssumptionActual.tsx'
import { Bar } from './bar/Bar.tsx'
import { BarLine } from './bar-line/BarLine.tsx'
import { BuiltTable } from './built-table/BuiltTable.tsx'
import { Figure } from './figure/Figure.tsx'
import { Line } from './line/Line.tsx'
import { Table } from './table/Table.tsx'

export type PanelProps = {
  data: PanelData
  level: 'trend' | 'all_data'
  stacked: boolean
  /** Asks a chart to draw its larger view too. */
  larger?: { onClose: () => void }
  /** What stands beside a row's label, by `rowKey` of its figure; a panel with no rows of its own ignores it. */
  rowMarkers?: Record<string, ReactNode>
  /** What a row offers under its explanation, by `rowKey` of its figure. */
  rowActions?: Record<string, ReactNode>
}
export type PanelComponent = (props: PanelProps) => JSX.Element

const COMPONENTS: Record<string, PanelComponent> = {
  line: Line,
  bar: Bar,
  bar_line: BarLine,
  table: Table,
  figure: Figure,
  assumption_actual: AssumptionActual,
  built_table: BuiltTable,
}

export function componentFor(type: string): PanelComponent | undefined {
  return Object.hasOwn(COMPONENTS, type) ? COMPONENTS[type] : undefined
}

const CHARTS = ['line', 'bar', 'bar_line', 'assumption_actual']

export const isChart = (type: string) => CHARTS.includes(type)

/** Whether the panel draws a plot at Trend and All data: a chart, or one figure's history. */
export const hasPlot = (type: string) => isChart(type) || type === 'figure'

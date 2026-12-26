import type { JSX, ReactNode } from 'react'

import type { Level, Panel, PanelData } from '../api/panels.ts'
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
  /** What stands beside a row's label, by `rowKey` of its figure; a panel with no rows of its own ignores it. */
  rowMarkers?: Record<string, ReactNode>
  /** What a row offers under its explanation, by `rowKey` of its figure. */
  rowActions?: Record<string, ReactNode>
}
export type PanelComponent = (props: PanelProps) => JSX.Element

type WorkingPanel = Extract<Panel, { broken: null }>

/** What the frame needs to know of a panel type, before and after its data arrives. */
type PanelKind = {
  component: PanelComponent
  /** Whether it draws a plot, which takes a chart's place in the grid and can be seen larger. */
  plot: boolean
  /** The rows and caption to hold room for while its data loads. */
  skeleton: (panel: WorkingPanel, level: Level) => { rows: number; caption: boolean }
  /** Whether an answer holds nothing it would draw. */
  isEmpty: (data: PanelData) => boolean
}

const hasBreakdown = (panel: WorkingPanel) => panel.series.some(({ figure }) => figure?.source === 'breakdown')

const tableRows = (panel: WorkingPanel) => (panel.table ? 7 : hasBreakdown(panel) ? 5 : panel.series.length)

const listed = (panel: WorkingPanel) => ({ rows: tableRows(panel), caption: panel.table === 'quarter_results' })

/** A chart lists its values only at All data, or beside a breakdown's members. */
const charted = (panel: WorkingPanel, level: Level) =>
  level === 'all_data' || hasBreakdown(panel) ? listed(panel) : { ...listed(panel), rows: 0 }

const hasNothing = ({ periods, table, members, headline }: PanelData) =>
  periods.length === 0 && !table?.rows.length && !members?.length && !headline

const KINDS: Record<WorkingPanel['type'], PanelKind> = {
  line: { component: Line, plot: true, skeleton: charted, isEmpty: hasNothing },
  bar: { component: Bar, plot: true, skeleton: charted, isEmpty: hasNothing },
  bar_line: { component: BarLine, plot: true, skeleton: charted, isEmpty: hasNothing },
  assumption_actual: { component: AssumptionActual, plot: true, skeleton: charted, isEmpty: hasNothing },
  figure: { component: Figure, plot: true, skeleton: charted, isEmpty: hasNothing },
  table: { component: Table, plot: false, skeleton: listed, isEmpty: hasNothing },
  built_table: { component: BuiltTable, plot: false, skeleton: listed, isEmpty: hasNothing },
}

/** A type this app does not know loads as a table and says so once its data arrives. */
const UNKNOWN: Omit<PanelKind, 'component'> = { plot: false, skeleton: listed, isEmpty: hasNothing }

const known = (type: string) => (Object.hasOwn(KINDS, type) ? KINDS[type as keyof typeof KINDS] : undefined)

export const kindOf = (type: string): Omit<PanelKind, 'component'> => known(type) ?? UNKNOWN

export const componentFor = (type: string): PanelComponent | undefined => known(type)?.component

export const hasPlot = (type: string) => kindOf(type).plot

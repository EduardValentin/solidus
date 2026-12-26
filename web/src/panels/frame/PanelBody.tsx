import { createElement } from 'react'

import type { Level, Panel, PanelData } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { PanelSkeleton } from '../../ui/ChartFrame.tsx'
import { State } from '../../ui/State.tsx'
import { componentFor, hasPlot, kindOf, type PanelProps } from '../registry.ts'
import { Glance } from './Glance.tsx'
import { TableNotes } from './PanelNotes.tsx'
import { UnknownType } from './UnknownType.tsx'

const NOT_AVAILABLE = 'Not available for this company'

export type BodyProps = {
  panel: Panel
  level: Level
  data: PanelData | undefined
  error: Error | null
  onRetry: () => void
} & Pick<PanelProps, 'rowMarkers' | 'rowActions'>

export function PanelBody({ panel, level, data, error, onRetry, ...drawing }: BodyProps) {
  if (panel.broken !== null) return <NotAvailable reason={panel.broken} />
  if (!data) {
    if (!error) {
      const { plot, skeleton } = kindOf(panel.type)
      return <PanelSkeleton plot={plot} series={panel.series.length} {...skeleton(panel, level)} />
    }
    return (
      <State kind="failure" action={<Button onClick={onRetry}>Try again</Button>}>
        <p>Failed to load</p>
        <p>{error.message}</p>
      </State>
    )
  }
  if (data.unavailable !== null) {
    return (
      <>
        <NotAvailable reason={data.unavailable} />
        <TableNotes data={data} level={level} />
      </>
    )
  }
  if (kindOf(panel.type).isEmpty(data)) {
    return (
      <>
        <State kind="empty">Nothing to show</State>
        <TableNotes data={data} level={level} />
      </>
    )
  }
  if (level === 'glance') return <Glance title={panel.title} data={data} />

  const Drawing = componentFor(panel.type)
  return Drawing ? (
    createElement(Drawing, { data, level, stacked: panel.stacked, ...drawing })
  ) : (
    <UnknownType type={panel.type} />
  )
}

/** Whether the body draws a plot, which can be seen larger. */
export function drawsPlot(panel: Panel, level: Level, data: PanelData | undefined) {
  if (level === 'glance' || !hasPlot(panel.type) || panel.broken !== null || !data) return false
  return data.unavailable === null && !kindOf(panel.type).isEmpty(data) && !data.series.every(hasNoValue)
}

const hasNoValue = ({ points }: PanelData['series'][number]) => points.every((point) => point.value === null)

export function NotAvailable({ reason }: { reason: string }) {
  return (
    <p role="status" className="inset-panel pb-4 text-control text-secondary">
      {reason.toLowerCase() === NOT_AVAILABLE.toLowerCase() ? NOT_AVAILABLE : reason}
    </p>
  )
}

import { createElement } from 'react'

import type { Level, Panel, PanelData } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { PanelSkeleton } from '../../ui/ChartFrame.tsx'
import { State } from '../../ui/State.tsx'
import { componentFor, hasPlot, type PanelProps } from '../registry.ts'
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
} & Pick<PanelProps, 'larger' | 'inspection' | 'rowMarkers' | 'rowActions'>

export function PanelBody({ panel, level, data, error, onRetry, ...drawing }: BodyProps) {
  if (panel.broken !== null) return <NotAvailable reason={panel.broken} />
  if (!data) {
    if (!error) {
      const plot = hasPlot(panel.type)
      const breakdown = panel.series.some(({ figure }) => figure?.source === 'breakdown')
      const table = !plot || level === 'all_data' || breakdown
      return (
        <PanelSkeleton
          plot={plot}
          series={panel.series.length}
          rows={table ? (panel.table ? 7 : breakdown ? 5 : panel.series.length) : 0}
          caption={panel.table === 'quarter_results'}
        />
      )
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
  if (isEmpty(data)) {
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
  return data.unavailable === null && !isEmpty(data) && !data.series.every(hasNoValue)
}

const hasNoValue = ({ points }: PanelData['series'][number]) => points.every((point) => point.value === null)

function isEmpty({ periods, table, members, headline }: PanelData) {
  return periods.length === 0 && !table?.rows.length && !members?.length && !headline
}

export function NotAvailable({ reason }: { reason: string }) {
  return (
    <p role="status" className="inset-panel pb-4 text-control text-secondary">
      {reason.toLowerCase() === NOT_AVAILABLE.toLowerCase() ? NOT_AVAILABLE : reason}
    </p>
  )
}

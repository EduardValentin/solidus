import { createElement } from 'react'

import type { Level, Panel, PanelData } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { componentFor, hasPlot, type PanelProps } from '../registry.ts'
import { Glance } from './Glance.tsx'
import { MissingSeries } from './MissingSeries.tsx'
import { TableNotes } from './TableNotes.tsx'
import { UnknownType } from './UnknownType.tsx'

const NOT_AVAILABLE = 'Not available for this company'

export type BodyProps = {
  panel: Panel
  level: Level
  data: PanelData | undefined
  error: Error | null
  onRetry: () => void
} & Pick<PanelProps, 'larger' | 'rowMarkers' | 'rowActions'>

export function PanelBody({ panel, level, data, error, onRetry, ...drawing }: BodyProps) {
  if (panel.broken !== null) return <NotAvailable reason={panel.broken} />
  if (!data) {
    if (!error) {
      return (
        <div className="inset-panel py-4">
          <Skeleton label="Loading" />
        </div>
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
        <MissingSeries series={data.series} />
      </>
    )
  }
  if (isEmpty(data)) {
    return (
      <>
        <State kind="empty">Nothing to show</State>
        <TableNotes notes={data.table?.notes ?? []} />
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

function NotAvailable({ reason }: { reason: string }) {
  return (
    <State kind="unavailable">
      <p>{NOT_AVAILABLE}</p>
      {reason.toLowerCase() !== NOT_AVAILABLE.toLowerCase() && <p>{reason}</p>}
    </State>
  )
}

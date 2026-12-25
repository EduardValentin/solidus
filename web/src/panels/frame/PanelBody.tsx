import { createElement } from 'react'

import type { Level, Panel, PanelData } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { componentFor, hasPlot, type PanelProps } from '../registry.ts'
import { Glance } from './Glance.tsx'
import { Headline } from './Headline.tsx'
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
  larger?: PanelProps['larger']
}

export function PanelBody({ panel, level, data, error, onRetry, larger }: BodyProps) {
  if (panel.broken !== null) return <NotAvailable reason={panel.broken} />
  if (!data) {
    if (!error) {
      return (
        <p className="my-14">
          <Spinner label="Loading" />
        </p>
      )
    }
    return (
      <div role="alert" className="my-14 text-size-note">
        <p className="text-concern">
          <span aria-hidden="true">× </span>Failed to load
        </p>
        <p className="my-8 text-muted">{error.message}</p>
        <Button onClick={onRetry}>Try again</Button>
      </div>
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
        <p className="my-14 text-size-note text-muted">
          <span aria-hidden="true">○ </span>Nothing to show
        </p>
        <TableNotes notes={data.table?.notes ?? []} />
      </>
    )
  }
  if (level === 'glance') return <Glance title={panel.title} data={data} />

  const Drawing = componentFor(panel.type)
  return (
    <>
      {data.headline && <Headline title={panel.title} headline={data.headline} />}
      {Drawing ? createElement(Drawing, { data, level, stacked: panel.stacked, larger }) : <UnknownType type={panel.type} />}
    </>
  )
}

/** Whether the body draws a plot, which can be seen larger. */
export function drawsPlot(panel: Panel, level: Level, data: PanelData | undefined) {
  if (level === 'glance' || !hasPlot(panel.type) || panel.broken !== null || !data) return false
  return data.unavailable === null && !isEmpty(data) && !data.series.every(hasNoValue)
}

/** Whether the body is a sentence or a few, with no chart and no table: such a panel is only as tall as they need. */
export function hasOnlyWords(panel: Panel, data: PanelData | undefined) {
  if (panel.broken !== null) return true
  if (!data) return false
  if (data.unavailable !== null || isEmpty(data)) return true
  return !data.table?.rows.length && !data.members?.length && data.series.every(hasNoValue)
}

const hasNoValue = ({ points }: PanelData['series'][number]) => points.every((point) => point.value === null)

function isEmpty({ periods, table, members, headline }: PanelData) {
  return periods.length === 0 && !table?.rows.length && !members?.length && !headline
}

function NotAvailable({ reason }: { reason: string }) {
  return (
    <div className="my-14 text-size-note text-muted">
      <p>
        <span aria-hidden="true">∅ </span>
        {NOT_AVAILABLE}
      </p>
      {reason.toLowerCase() !== NOT_AVAILABLE.toLowerCase() && <p className="mt-4">{reason}</p>}
    </div>
  )
}

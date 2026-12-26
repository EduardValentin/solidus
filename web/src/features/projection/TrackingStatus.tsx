import type { ReactNode } from 'react'

import type { CaseName, Projection, ProjectionTracking } from '../../api/projections.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { formatFigure, rowUnitWords } from '../../ui/format.ts'
import { Panel } from '../../ui/Panel.tsx'
import { Status } from '../../ui/Status.tsx'

type Tracked = ProjectionTracking['cases'][number]['assumptions'][number]
type Node = Projection['nodes'][number]

const COLUMNS = ['Fiscal year', 'Assumed', 'Reported', 'Status']

type Props = { projection: Projection; tracking: ProjectionTracking; case: CaseName }

/** How each assumption of one case stands against what was reported; the service judges, this only shows. */
export function TrackingStatus({ projection, tracking, case: shown }: Props) {
  const found = tracking.cases.find((each) => each.case === shown)
  if (!found) return null

  const judged = new Map(found.assumptions.map((each) => [each.node, each]))

  return (
    <Panel title="Tracking" inset="flush">
      <DataTable
        fit
        caption="Tracked assumptions"
        unit="Assumption"
        columns={COLUMNS.map((column) => ({ key: column, label: column }))}
        rows={projection.nodes
          .filter((node) => node.kind === 'assumption')
          .flatMap((node) => assumptionRows(node, judged.get(node.name)))}
        notes={<p className="py-3">{tracking.rule}</p>}
      />
    </Panel>
  )
}

/** The completed year, then a year in progress apart from it, each with its own status. */
function assumptionRows(node: Node, tracked: Tracked | undefined) {
  const label = (
    <div className="wrap-anywhere">
      <div>{node.label}</div>
      <div className="text-caption font-normal text-secondary">{rowUnitWords(node.unit)}</div>
    </div>
  )
  const row = (key: string, values: ReactNode[]) => ({ key: `${node.name}-${key}`, label, values })

  if (!tracked) return [row('untracked', [null, null, null, <Status key="status" status="missing" label="Not tracked" />])]

  const { completed, in_progress: running, unit, reason, status } = tracked
  const inProgress =
    running &&
    row('running', [
      <span key="period">
        TTM to Q{running.fiscal_quarter} FY{running.fiscal_year}
        <span className="block text-caption text-secondary">In progress</span>
      </span>,
      formatFigure(running.assumed, unit),
      formatFigure(running.reported, unit),
      <Status key="status" status={running.status} />,
    ])
  if (!completed && inProgress) return [inProgress]

  const done = row('completed', [
    completed ? `FY${completed.fiscal_year}` : null,
    formatFigure(completed?.assumed ?? null, unit),
    completed ? formatFigure(completed.reported, unit) : reason,
    <Status key="status" status={status} />,
  ])
  return inProgress ? [done, inProgress] : [done]
}

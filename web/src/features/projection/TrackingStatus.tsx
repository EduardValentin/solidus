import type { ReactNode } from 'react'

import type { CaseName, Projection, ProjectionTracking } from '../../api/projections.ts'
import { CellWords, DataTable } from '../../ui/DataTable.tsx'
import { formatFigure, rowUnitWords } from '../../ui/format.ts'
import { Panel } from '../../ui/Panel.tsx'
import { Status } from '../../ui/Status.tsx'
import { Text } from '../../ui/Text.tsx'

type Tracked = ProjectionTracking['cases'][number]['assumptions'][number]
type Node = Projection['nodes'][number]

const COLUMNS = [
  { key: 'year', label: 'Fiscal year' },
  { key: 'assumed', label: 'Assumed' },
  { key: 'reported', label: 'Reported' },
  { key: 'status', label: 'Status' },
] as const

type Props = { projection: Projection; tracking: ProjectionTracking; case: CaseName }

/** How each assumption of one case stands against what was reported; the service judges, this only shows. */
export function TrackingStatus({ projection, tracking, case: shown }: Props) {
  const found = tracking.cases.find((each) => each.case === shown)
  if (!found) return null

  const judged = new Map(found.assumptions.map((each) => [each.node, each]))

  return (
    <Panel id="tracking" tabIndex={-1} className="scroll-mt-32 medium:scroll-mt-16" title="Tracking" inset="flush">
      <DataTable
        fit
        caption="Tracked assumptions"
        unit="Assumption"
        columns={COLUMNS}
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
      <Text kind="note" as="p">
        {rowUnitWords(node.unit)}
      </Text>
    </div>
  )
  const row = (key: string, values: Record<(typeof COLUMNS)[number]['key'], ReactNode>) => ({
    key: `${node.name}-${key}`,
    label,
    values,
  })

  if (!tracked)
    return [
      row('untracked', {
        year: null,
        assumed: null,
        reported: null,
        status: <Status status="missing" label="Not tracked" />,
      }),
    ]

  const { completed, in_progress: running, unit, reason, status } = tracked
  const inProgress =
    running &&
    row('running', {
      year: (
        <span key="period">
          TTM to Q{running.fiscal_quarter} FY{running.fiscal_year}
          <Text kind="note" className="block">
            In progress
          </Text>
        </span>
      ),
      assumed: formatFigure(running.assumed, unit),
      reported: formatFigure(running.reported, unit),
      status: <Status status={running.status} />,
    })
  if (!completed && inProgress) return [inProgress]

  const done = row('completed', {
    year: completed ? `FY${completed.fiscal_year}` : null,
    assumed: formatFigure(completed?.assumed ?? null, unit),
    reported: completed ? formatFigure(completed.reported, unit) : reason && <CellWords>{reason}</CellWords>,
    status: <Status status={status} />,
  })
  return inProgress ? [done, inProgress] : [done]
}

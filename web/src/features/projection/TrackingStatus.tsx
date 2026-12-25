import type { CaseName, Projection, ProjectionTracking } from '../../api/projections.ts'
import { CELL, ROW_HEADING, ScrollRegion } from '../../panels/frame/tableParts.tsx'
import { boxStyle } from '../../ui/boxStyle.ts'
import { formatFigure, rowUnitWords } from '../../ui/format.ts'
import { StatusMarker } from '../../ui/StatusMarker.tsx'

type Tracked = ProjectionTracking['cases'][number]['assumptions'][number]
type Node = Projection['nodes'][number]

const WRAPPED = `${CELL} min-w-row-label whitespace-normal`
const COLUMNS = ['Fiscal year', 'Assumed', 'Reported', 'Status']

type Props = { projection: Projection; tracking: ProjectionTracking; case: CaseName }

/** How each assumption of one case stands against what was reported; the service judges, this only shows. */
export function TrackingStatus({ projection, tracking, case: shown }: Props) {
  const found = tracking.cases.find((each) => each.case === shown)
  if (!found) return null

  const judged = new Map(found.assumptions.map((each) => [each.node, each]))

  return (
    <section className={boxStyle}>
      <h2 className="mt-0">Tracking</h2>
      <ScrollRegion label="Tracking">
        <thead className="text-muted">
          <tr>
            <th scope="col" className={ROW_HEADING}>
              Assumption
            </th>
            {COLUMNS.map((column) => (
              <th key={column} scope="col" className={`${CELL} font-label`}>
                {column}
              </th>
            ))}
          </tr>
        </thead>
        {projection.nodes
          .filter((node) => node.kind === 'assumption')
          .map((node) => (
            <AssumptionRows key={node.name} node={node} tracked={judged.get(node.name)} />
          ))}
      </ScrollRegion>
      <p className="mb-0 text-size-note text-muted">{tracking.rule}</p>
    </section>
  )
}

/** The completed year, then a year in progress apart from it, each with its own status. */
function AssumptionRows({ node, tracked }: { node: Node; tracked: Tracked | undefined }) {
  const { completed, in_progress: running } = tracked ?? {}
  const lines = tracked && completed && running ? 2 : 1
  const heading = (
    <th scope="row" rowSpan={lines} className={ROW_HEADING}>
      <div>{node.label}</div>
      <div className="mt-4 text-size-caption font-body text-muted">{rowUnitWords(node.unit)}</div>
    </th>
  )

  if (!tracked) {
    return (
      <tbody>
        <tr>
          {heading}
          <td colSpan={COLUMNS.length} className={`${CELL} text-muted`}>
            Not tracked
          </td>
        </tr>
      </tbody>
    )
  }

  const inProgress = running && (
    <>
      <td className={WRAPPED}>
        in progress, trailing twelve months through Q{running.fiscal_quarter} FY{running.fiscal_year}
      </td>
      <td className={CELL}>{formatFigure(running.assumed, tracked.unit)}</td>
      <td className={CELL}>{formatFigure(running.reported, tracked.unit)}</td>
      <td className={CELL}>
        <StatusMarker status={running.status} />
      </td>
    </>
  )

  return (
    <tbody>
      <tr>
        {heading}
        {completed || !running ? (
          <>
            <td className={CELL}>{completed ? `FY${completed.fiscal_year}` : '—'}</td>
            <td className={CELL}>{formatFigure(completed?.assumed ?? null, tracked.unit)}</td>
            <td className={WRAPPED}>{completed ? formatFigure(completed.reported, tracked.unit) : tracked.reason}</td>
            <td className={CELL}>
              <StatusMarker status={tracked.status} />
            </td>
          </>
        ) : (
          inProgress
        )}
      </tr>
      {lines === 2 && <tr>{inProgress}</tr>}
    </tbody>
  )
}

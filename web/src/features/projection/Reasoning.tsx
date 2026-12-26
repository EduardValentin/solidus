import type { Projection } from '../../api/projections.ts'
import { Panel } from '../../ui/Panel.tsx'
import { Prose } from '../../ui/Prose.tsx'

/** Why the projection is what it is: its lens, its rationale and the basis of each assumption that has one. */
export function Reasoning({ projection: { lens, rationale, nodes } }: { projection: Projection }) {
  const reasoned = nodes.filter((node) => node.basis !== null)
  if (lens === null && rationale === null && reasoned.length === 0) return null

  return (
    <Panel title="Reasoning">
      <div className="wrap-anywhere">
        <Prose>
          {lens !== null && <p className="font-semibold">Lens: {lens}</p>}
          {rationale !== null && <p className="whitespace-pre-line">{rationale}</p>}
          {reasoned.length > 0 && (
            <dl className="grid gap-3">
              {reasoned.map((node) => (
                <div key={node.name}>
                  <dt className="text-control font-medium text-secondary">{node.label}</dt>
                  <dd>{node.basis}</dd>
                </div>
              ))}
            </dl>
          )}
        </Prose>
      </div>
    </Panel>
  )
}

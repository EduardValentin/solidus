import type { Projection } from '../../api/projections.ts'
import { Facts } from '../../ui/Facts.tsx'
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
            <Facts stacked facts={reasoned.map((node) => [node.label, node.basis])} />
          )}
        </Prose>
      </div>
    </Panel>
  )
}

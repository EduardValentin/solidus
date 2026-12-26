import type { Projection } from '../../api/projections.ts'
import { boxStyle } from '../../ui/boxStyle.ts'

/** Why the projection is what it is: its lens, its rationale and the basis of each assumption that has one. */
export function Reasoning({ projection: { lens, rationale, nodes } }: { projection: Projection }) {
  const reasoned = nodes.filter((node) => node.basis !== null)
  if (lens === null && rationale === null && reasoned.length === 0) return null

  return (
    <section className={`${boxStyle} wrap-anywhere`}>
      <h2 className="mt-0">Reasoning</h2>
      {lens !== null && <p className="font-label">Lens: {lens}</p>}
      {rationale !== null && <p className="mt-9 max-w-[65ch] whitespace-pre-line">{rationale}</p>}
      {reasoned.length > 0 && (
        <dl className="m-0 mt-14">
          {reasoned.map((node) => (
            <div key={node.name} className="mt-9">
              <dt className="text-size-note text-muted">{node.label}</dt>
              <dd className="m-0 max-w-[65ch]">{node.basis}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  )
}

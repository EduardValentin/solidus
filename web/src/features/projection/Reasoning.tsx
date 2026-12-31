import type { Projection } from '../../api/projections.ts'
import { Facts } from '../../ui/Facts.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { Reading } from '../reading/Reading.tsx'
import { original } from '../reading/revisions.ts'

const contrary = /^Contradicts the lens:\s*/i

export function Reasoning({ projection: { company, lens, rationale, nodes } }: { projection: Projection }) {
  const reasoned = nodes.filter((node) => node.basis !== null)
  if (lens === null && rationale === null && reasoned.length === 0) return null

  const paragraphs = rationale?.trim().split(/\n\s*\n/) ?? []
  const evidence = paragraphs.filter((part) => contrary.test(part))
  const argument = paragraphs
    .filter((part) => !contrary.test(part))
    .join('\n\n')
    .replace(/(^|[.!?]\s+)(In the (?:bull|base|bear) case,)/g, '$1\n\n**$2**')
  return (
    <Panel id="reasoning" tabIndex={-1} title="Reasoning" meta={lens && `Lens: ${lens}`}>
      <div className="@container">
        <div className="grid min-w-0 items-start gap-6 border-t border-rule pt-5 @pair:grid-cols-2 @pair:gap-10">
          {(argument || evidence.length > 0) && (
            <div className="grid min-w-0 gap-5">
              {argument && <Reading ticker={company} base={original('projection:argument', 'Reasoning', argument)} />}
              {evidence.length > 0 && (
                <div className="border-l-2 border-warn pl-4">
                  <h3 className="mb-2 font-semibold text-warn">Evidence against the lens</h3>
                  <ul className="grid list-disc gap-2 pl-4">
                    {evidence.map((part, index) => (
                      <li key={index}><Reading ticker={company} base={original('projection:evidence:' + index, 'Evidence against the lens', part.replace(contrary, ''))} /></li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
          {reasoned.length > 0 && (
            <div className="grid min-w-0 gap-4">
              <h3 className="font-semibold">Assumptions</h3>
              {reasoned.map((node) => (
                <div key={node.name} className="border-t border-rule pt-3">
                  <Facts stacked facts={[[node.label, <Reading ticker={company} base={original('projection:node:' + node.name, node.label, node.basis!)} />]]} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Panel>
  )
}

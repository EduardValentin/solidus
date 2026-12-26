import { Link } from 'react-router'

import type { Verdict } from '../../api/projections.ts'
import { Badge } from '../../ui/Badge.tsx'
import { signedPercent } from '../../ui/format.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { CASES } from './cases.ts'

const CONCLUSIONS = { investable: 'Investable', uninvestable: 'Uninvestable' }

/** What a company's verdict concludes, beside the returns of the moment. Its text is on the Research page. */
export function VerdictSummary({ verdict }: { verdict: Verdict }) {
  const { company, state, returns, returns_note, needs_renewal, rests_on, projection_changed_since } = verdict

  return (
    <>
      {state === 'missing' && <p>No verdict yet.</p>}
      {state === 'has_findings' && (
        <p className="text-watch">This verdict has findings and is not shown as passed.</p>
      )}
      {state === 'passed' && <Conclusion verdict={verdict} />}
      {needs_renewal && (
        <p className="mt-9 flex flex-wrap items-center gap-8 text-size-note text-muted">
          <Badge tone="watch" symbol="↻">
            Needs renewal
          </Badge>
          <span>Rests on {rests_on}</span>
        </p>
      )}
      {projection_changed_since && (
        <p className="mt-9 text-size-note text-watch">The projection changed after this verdict.</p>
      )}
      <dl className="m-0 mt-14 flex flex-wrap gap-x-20 gap-y-4">
        {CASES.map(({ value, label }) => (
          <div key={value} className="flex items-baseline gap-6">
            <dt className="text-size-note text-muted">{label}</dt>
            <dd className="m-0">{returns[value] === null ? '—' : signedPercent(returns[value])}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-size-note text-muted">{returns_note}</p>
      {state !== 'missing' && (
        <Link to={`/companies/${company}/research#section-verdict`} className={linkStyle}>
          Read the verdict
        </Link>
      )}
    </>
  )
}

function Conclusion({ verdict: { conclusion, business_fundamentals, management } }: { verdict: Verdict }) {
  return (
    <>
      <p className="mt-4 text-size-brand leading-title font-heading">{conclusion && CONCLUSIONS[conclusion]}</p>
      <p className="mt-9">Business fundamentals: {business_fundamentals}</p>
      <p>Management: {management}</p>
    </>
  )
}

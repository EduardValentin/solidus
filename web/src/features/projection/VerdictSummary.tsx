import { ArrowRight } from 'lucide-react'

import type { Verdict } from '../../api/projections.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { Facts } from '../../ui/Facts.tsx'
import { signedPercent } from '../../ui/format.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Status } from '../../ui/Status.tsx'
import { CASES } from './cases.ts'

const CONCLUSIONS = { investable: 'Investable', uninvestable: 'Uninvestable' }

/** What a company's verdict concludes, beside the returns of the moment. Its text is on the Research page. */
export function VerdictSummary({ verdict }: { verdict: Verdict }) {
  const { company, state, returns, returns_note, needs_renewal, rests_on, projection_changed_since } = verdict

  return (
    <div className="grid min-w-0 justify-items-start gap-3 text-control">
      {state === 'missing' && <p>No verdict yet.</p>}
      {state === 'has_findings' && (
        <Notice tone="watch">This verdict has findings and is not shown as passed.</Notice>
      )}
      {state === 'passed' && <Conclusion verdict={verdict} />}
      {needs_renewal && (
        <p className="flex flex-wrap items-center gap-2">
          <Status status="needs_renewal" />
          <span className="text-secondary">Rests on {rests_on}</span>
        </p>
      )}
      {projection_changed_since && <Notice tone="watch">The projection changed after this verdict.</Notice>}
      <div className="w-full max-w-60">
        <Facts
          facts={CASES.map(({ value, label }) => [
            label,
            returns[value] === null ? '—' : signedPercent(returns[value]),
          ])}
        />
      </div>
      <p className="text-caption text-secondary">{returns_note}</p>
      {state !== 'missing' && (
        <ButtonLink
          to={`/companies/${company}/research#section-verdict`}
          variant="plain"
          trailing={ArrowRight}
          className="-ml-3"
        >
          Read the verdict
        </ButtonLink>
      )}
    </div>
  )
}

function Conclusion({ verdict: { conclusion, business_fundamentals, management } }: { verdict: Verdict }) {
  return (
    <div className="grid gap-1">
      <p className="text-heading font-semibold">{conclusion && CONCLUSIONS[conclusion]}</p>
      <p>Business fundamentals: {business_fundamentals}</p>
      <p>Management: {management}</p>
    </div>
  )
}

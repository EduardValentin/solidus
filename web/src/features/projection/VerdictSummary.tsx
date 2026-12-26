import { ArrowRight } from 'lucide-react'

import type { Verdict } from '../../api/projections.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Status } from '../../ui/Status.tsx'
import { Text } from '../../ui/Text.tsx'

const CONCLUSIONS = { investable: 'Investable', uninvestable: 'Uninvestable' }

/** What a company's verdict concludes; the returns stand above it, its text is on the Research page. */
export function VerdictSummary({ verdict }: { verdict: Verdict }) {
  const { company, state, returns_note, needs_renewal, rests_on, projection_changed_since } = verdict

  return (
    <div className="grid min-w-0 justify-items-start gap-3 text-control">
      {state === 'missing' && <p>No verdict yet.</p>}
      {state === 'has_findings' && (
        <Notice tone="warn">This verdict has findings and is not shown as passed.</Notice>
      )}
      {state === 'passed' && <Conclusion verdict={verdict} />}
      {needs_renewal && (
        <p className="flex flex-wrap items-center gap-2">
          <Status status="needs_renewal" />
          <span className="text-secondary">Rests on {rests_on}</span>
        </p>
      )}
      {projection_changed_since && <Notice tone="warn">The projection changed after this verdict.</Notice>}
      <Text kind="note" as="p">
        {returns_note}
      </Text>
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

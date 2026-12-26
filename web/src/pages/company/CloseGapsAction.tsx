import { useState } from 'react'

import type { CompanyStatus } from '../../api/companies.ts'
import { isActive, useActiveRuns, useLastRun, type Run } from '../../api/runs.ts'
import { StartRunDialog } from '../../features/runs/StartRunDialog.tsx'
import { Button } from '../../ui/Button.tsx'
import { day } from '../../ui/format.ts'

const KIND = 'close_gaps'

type Props = { company: CompanyStatus; onStarted: (run: Run) => void }

/** Offers to close a company's gaps, and says when that was last tried; nothing without gaps. */
export function CloseGapsAction({ company, onStarted }: Props) {
  const { gaps } = company
  if (!gaps || gaps.groups.length === 0) return null
  return <CloseGaps ticker={company.ticker} onStarted={onStarted} />
}

function CloseGaps({ ticker, onStarted }: { ticker: string; onStarted: (run: Run) => void }) {
  const { data: active } = useActiveRuns(ticker)
  const { data: last } = useLastRun(ticker, KIND)
  const [asking, setAsking] = useState(false)
  const offered = active !== undefined && !active.some((run) => run.kind === KIND)

  return (
    <div>
      {last && !isActive(last) && (
        <p className="my-4 whitespace-pre-line text-control text-secondary">
          Closing was last tried on {day(last.finished_at ?? last.created_at)}:{' '}
          {last.result ?? last.error ?? last.status_label}
        </p>
      )}
      {offered && (
        <Button variant="primary" className="mt-3" onClick={() => setAsking(true)}>
          Close gaps
        </Button>
      )}
      {asking && (
        <StartRunDialog
          title="Close gaps"
          sentence={`The collector reads the filed statements of ${ticker} and its peers and proposes a source for each gap. The service tests each proposal and keeps only what passes.`}
          kind={KIND}
          company={ticker}
          request={{}}
          onStarted={(run) => {
            setAsking(false)
            onStarted(run)
          }}
          onClose={() => setAsking(false)}
        />
      )}
    </div>
  )
}

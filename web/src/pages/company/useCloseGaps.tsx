import { useState } from 'react'

import { isActive, useActiveRuns, useLastRun, type Run } from '../../api/runs.ts'
import { StartRunDialog } from '../../features/runs/StartRunDialog.tsx'
import { Button } from '../../ui/Button.tsx'
import { day } from '../../ui/format.ts'

const KIND = 'close_gaps'

export function useCloseGaps(ticker: string, onStarted: (run: Run) => void) {
  const { data: active } = useActiveRuns(ticker)
  const { data: last } = useLastRun(ticker, KIND)
  const [asking, setAsking] = useState(false)
  const offered = active !== undefined && !active.some((run) => run.kind === KIND)

  return {
    history: last && !isActive(last) && (
      <p className="my-4 whitespace-pre-line text-control text-secondary">
        Closing was last tried on {day(last.finished_at ?? last.created_at)}:{' '}
        {last.result ?? last.error ?? last.status_label}
      </p>
    ),
    action: offered && (
      <Button variant="primary" onClick={() => setAsking(true)}>
        Close gaps
      </Button>
    ),
    confirmation: asking && (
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
    ),
  }
}

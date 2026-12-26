import { useRef } from 'react'

import type { Run } from '../../api/runs.ts'
import { RunProgress } from '../../features/runs/RunProgress.tsx'
import { useShownRuns } from './useShownRuns.ts'

/** The progress of the runs a page of a company shows, and how to show the one just started. */
export function useRunViews(ticker: string) {
  const { runIds, nameRun } = useShownRuns(ticker)
  const startedRunRef = useRef<number>(undefined)

  const follow = (run: Run) => {
    startedRunRef.current = run.id
    nameRun(run.id)
  }
  // The button of the run just started is gone, so the focus goes to the run's heading.
  const views = runIds.map((runId) => <RunProgress key={runId} runId={runId} focusRequestRef={startedRunRef} />)

  return { views, follow }
}

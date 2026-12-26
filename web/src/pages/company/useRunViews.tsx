import { useEffect, useRef, type RefObject } from 'react'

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
  const views = runIds.map((runId) => <ShownRun key={runId} runId={runId} startedRunRef={startedRunRef} />)

  return { views, follow }
}

/** Takes the focus to the heading of the run just started, whose button is gone. */
function ShownRun({ runId, startedRunRef }: { runId: number; startedRunRef: RefObject<number | undefined> }) {
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (startedRunRef.current !== runId) return
    startedRunRef.current = undefined
    box.current?.querySelector('h2')?.focus()
  })

  return (
    <div ref={box}>
      <RunProgress runId={runId} />
    </div>
  )
}

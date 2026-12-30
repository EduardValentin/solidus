import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useEffectEvent, useRef } from 'react'

import { isActive, isCompanyReply, useRun, type Run } from '../../api/runs.ts'
import { threadKey } from '../../api/thread.ts'

/** Calls back each time the run is seen to end, and reads again what a run of the company may have changed. */
export function useRunEnded(runId: number | undefined, ticker: string, onEnded?: (run: Run) => void) {
  const client = useQueryClient()
  const run = useRun(runId).data
  const seenActive = useRef<number>(undefined)

  const ended = useEffectEvent((endedRun: Run) => {
    const changed = [
      ['layout', ticker],
      ['panel-data', ticker],
      ['explain', ticker],
      ['company', ticker],
      ['companies'],
      ['research', ticker],
      ['quarter-update', ticker],
      ['runs'],
    ]
    if (isCompanyReply(endedRun)) changed.push(threadKey(endedRun.company))
    for (const queryKey of changed) {
      client.invalidateQueries({ queryKey })
    }
    onEnded?.(endedRun)
  })

  useEffect(() => {
    if (!run) return
    if (isActive(run)) {
      seenActive.current = run.id
    } else if (seenActive.current === run.id) {
      seenActive.current = undefined
      ended(run)
    }
  }, [run])
}

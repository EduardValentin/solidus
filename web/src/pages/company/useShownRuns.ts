import { useState } from 'react'
import { useSearchParams } from 'react-router'

import { useActiveRuns } from '../../api/runs.ts'

/**
 * The runs the company page shows: the one the address names, as `?run=7`, and the company's working run, else
 * its newest waiting one. That one stays shown after it ends, until another starts.
 */
export function useShownRuns(ticker: string) {
  const [params, setParams] = useSearchParams()
  const { data: active } = useActiveRuns(ticker)
  const [followed, setFollowed] = useState<number>()
  const current = active?.find((run) => run.status === 'running') ?? active?.[0]
  if (current && current.id !== followed) setFollowed(current.id)

  const value = params.get('run') ?? ''
  const named = /^[1-9]\d*$/.test(value) ? Number(value) : undefined
  const runIds = [...new Set([named, followed])].filter((id) => id !== undefined)

  function nameRun(runId: number) {
    setParams(
      (now) => {
        now.set('run', String(runId))
        return now
      },
      { replace: true },
    )
  }

  return { runIds, nameRun }
}

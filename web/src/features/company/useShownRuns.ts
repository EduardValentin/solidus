import { useDeferredValue, useState } from 'react'
import { useSearchParams } from 'react-router'

import { isActive, useActiveRuns, useRun } from '../../api/runs.ts'
import { namedRunId } from '../runs/namedRunId.ts'
import { useSearchChange } from './useSearchChange.ts'

/**
 * The runs the company page shows: the one the address names, as `?run=7`, and the company's working run, else
 * its newest waiting one. A working run stays shown until its end was seen and another run works.
 */
export function useShownRuns(ticker: string) {
  const [params] = useSearchParams()
  const changeSearch = useSearchChange()
  const { data: active } = useActiveRuns(ticker)
  const [followed, setFollowed] = useState<number>()
  const { data: followedRun } = useRun(followed)
  // Deferred by one render, so that the run's view announces the end and has the company read again before it goes.
  const endSeen = useDeferredValue(followedRun !== undefined && !isActive(followedRun) ? followedRun.id : undefined)

  const working = active?.find((run) => run.status === 'running')
  const stillWaits = active?.some((run) => run.id === followed && run.status === 'queued')
  const mayLeave = followed === endSeen || stillWaits
  const next = followed === undefined ? (working ?? active?.[0]) : mayLeave ? working : undefined
  if (next && next.id !== followed) setFollowed(next.id)

  const named = namedRunId(params)
  const { data: namedRun } = useRun(named)
  const waiting = endSeen === followed ? active?.find((run) => run.status === 'queued') : undefined
  const candidates = [followedRun, namedRun, waiting]
  const current = candidates.find((run) => run?.status === 'running') ?? candidates.find((run) => run?.status === 'queued')
  const runId = current?.id ?? followed ?? named
  const runIds = [...new Set([named, waiting?.id, followed])].filter((id) => id !== undefined)

  const nameRun = (runId: number) => changeSearch((now) => now.set('run', String(runId)))

  return { runIds, nameRun, runId }
}

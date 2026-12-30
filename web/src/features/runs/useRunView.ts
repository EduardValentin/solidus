import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef } from 'react'

import { invalidateProjection, verdictKey } from '../../api/projections.ts'
import { useRun, useRunEvents } from '../../api/runs.ts'
import { useRunEnded } from './useRunEnded.ts'

/**
 * What a place that shows one run reads and keeps. The place that calls it is mounted before the run arrives,
 * so that nothing mounts later and reads the run a second time.
 */
export function useRunView(runId: number) {
  const { data: run, error, refetch } = useRun(runId)
  const { events } = useRunEvents(runId)
  const client = useQueryClient()
  useRunEnded(runId, run?.company ?? '', (ended) => {
    if (ended.kind === 'propose_projection') invalidateProjection(client, ended.company)
    if (ended.kind === 'verdict') client.invalidateQueries({ queryKey: verdictKey(ended.company) })
  })
  const outcomeRef = useRef<HTMLElement>(null)
  const stopGone = useRef(false)
  const onStopGone = useCallback(() => {
    stopGone.current = true
  }, [])

  // The Stop button left with the focus on it: the run's outcome takes it over.
  useEffect(() => {
    if (!stopGone.current || !outcomeRef.current) return
    stopGone.current = false
    outcomeRef.current.focus()
  })

  return { run, error, refetch, events, outcomeRef, onStopGone }
}

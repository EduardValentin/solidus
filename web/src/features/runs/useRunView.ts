import { useCallback, useEffect, useRef } from 'react'

import { useRun, useRunEvents } from '../../api/runs.ts'
import { useRunEnded } from './useRunEnded.ts'

/**
 * What a place that shows one run reads and keeps. The place that calls it is mounted before the run arrives,
 * so that nothing mounts later and reads the run a second time.
 */
export function useRunView(runId: number) {
  const { data: run, error, refetch } = useRun(runId)
  const { events } = useRunEvents(runId)
  useRunEnded(runId, run?.company ?? '')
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

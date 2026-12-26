import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { projectionKey, trackingKey } from '../../api/projections.ts'
import { runKey } from '../../api/runs.ts'
import { threadKey, useThread } from '../../api/thread.ts'
import { useRunEnded } from '../runs/useRunEnded.ts'

const REPLY_POLL_MS = 2000

/** The reply being written for a company, or null. The history is read again until it has ended, and then what its run may have changed. */
export function useWorkingReply(ticker: string) {
  const client = useQueryClient()
  const working = useThread(ticker).data?.pages[0].working ?? null
  const isWorking = working !== null
  const [followed, setFollowed] = useState<number>()
  if (working && working.run_id !== followed) setFollowed(working.run_id)
  const ended = isWorking ? undefined : followed

  useRunEnded(followed, ticker, () => {
    client.invalidateQueries({ queryKey: projectionKey(ticker) })
    client.invalidateQueries({ queryKey: trackingKey(ticker) })
  })

  // A run is not polled, so it is read again here to be seen to have ended.
  useEffect(() => {
    if (ended !== undefined) client.invalidateQueries({ queryKey: runKey(ended) })
  }, [client, ended])

  useEffect(() => {
    if (!isWorking) return
    const timer = setInterval(
      () => client.invalidateQueries({ queryKey: threadKey(ticker) }, { cancelRefetch: false }),
      REPLY_POLL_MS,
    )
    return () => clearInterval(timer)
  }, [client, ticker, isWorking])

  return working
}

import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'

import { threadKey, useThread } from '../../api/thread.ts'

const REPLY_POLL_MS = 2000

/** The reply being written for a company, or null. The history is read again until it has ended. */
export function useWorkingReply(ticker: string) {
  const client = useQueryClient()
  const working = useThread(ticker).data?.pages[0].working ?? null
  const isWorking = working !== null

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

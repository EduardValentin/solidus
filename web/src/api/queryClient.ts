import { QueryClient } from '@tanstack/react-query'

import { ApiError } from './client.ts'

const RETRY_DELAY_MS = 500

const isRefusal = (error: Error) => error instanceof ApiError && error.status >= 400 && error.status < 500

/** A refused read is shown at once; any other failure is tried once more. */
export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: (failures, error) => failures < 1 && !isRefusal(error), retryDelay: RETRY_DELAY_MS },
    },
  })
}

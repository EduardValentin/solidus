import { useQuery } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'

export type QuarterUpdate = components['schemas']['QuarterUpdatePreview']

/** What an update for the company's new quarter would renew, and whether one is offered. */
export function useQuarterUpdate(ticker: string) {
  return useQuery({
    queryKey: ['quarter-update', ticker],
    queryFn: () => request<QuarterUpdate>('GET', `/companies/${encodeURIComponent(ticker)}/quarter-update`),
  })
}

import { useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'

export type UsageReport = components['schemas']['UsageReport']
export type UsageRun = components['schemas']['UsageRun']
export type UsageTotal = components['schemas']['UsageTotal']
export type ModelUsage = UsageRun['usage'][number]

export const RUNS_PER_PAGE = 50

export function useUsage(company: string | null, offset: number) {
  return useQuery({
    queryKey: ['usage', company, offset],
    queryFn: () => {
      const query = new URLSearchParams({ limit: String(RUNS_PER_PAGE), offset: String(offset) })
      if (company) query.set('company', company)
      return request<UsageReport>('GET', `/usage?${query}`)
    },
  })
}

/** Reads the shown pages again, as a run started since then moves every older one down. */
export function useRereadUsage(company: string | null) {
  const client = useQueryClient()
  return () => client.invalidateQueries({ queryKey: ['usage', company] })
}

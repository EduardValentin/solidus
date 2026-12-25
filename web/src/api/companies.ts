import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'

export type CompanyEntry = components['schemas']['CompanyEntry']
export type Job = components['schemas']['JobAnswer']
export type SearchMatch = components['schemas']['SearchMatch']
type FavouriteAnswer = components['schemas']['FavouriteAnswer']

const LIST_POLL_MS = 5000
const JOB_POLL_MS = 2000

const COMPANIES = ['companies']

const isWaiting = (job: Job) => job.status === 'queued' || job.status === 'running'

export const listRefetchInterval = (companies: CompanyEntry[] | undefined) =>
  companies?.some((company) => company.jobs.some(isWaiting)) ? LIST_POLL_MS : false

export const jobRefetchInterval = (job: Job | undefined) => (job && isWaiting(job) ? JOB_POLL_MS : false)

export function useCompanies() {
  return useQuery({
    queryKey: COMPANIES,
    queryFn: () => request<CompanyEntry[]>('GET', '/companies'),
    refetchInterval: (query) => listRefetchInterval(query.state.data),
  })
}

export function useCompanySearch(query: string) {
  return useQuery({
    queryKey: [...COMPANIES, 'search', query],
    queryFn: () => request<SearchMatch[]>('GET', `/companies/search?query=${encodeURIComponent(query)}`),
    enabled: query.trim() !== '',
  })
}

export function useRequestLoad() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (ticker: string) => request<Job>('POST', `/companies/${encodeURIComponent(ticker)}/load`),
    onSuccess: () => client.invalidateQueries({ queryKey: COMPANIES }),
  })
}

export function useSetFavourite() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ ticker, favourite }: { ticker: string; favourite: boolean }) =>
      request<FavouriteAnswer>('PUT', `/companies/${encodeURIComponent(ticker)}/favourite`, { favourite }),
    onSuccess: () => client.invalidateQueries({ queryKey: COMPANIES }),
  })
}

export function useJob(id: number | null) {
  return useQuery({
    queryKey: ['job', id],
    queryFn: () => request<Job>('GET', `/jobs/${id}`),
    enabled: id !== null,
    refetchInterval: (query) => jobRefetchInterval(query.state.data),
  })
}

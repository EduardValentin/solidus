import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'

import { ApiError, request } from './client.ts'
import type { components } from './schema'

export type CompanyEntry = components['schemas']['CompanyEntry']
export type CompanyStatus = components['schemas']['CompanyStatus']
export type Job = components['schemas']['JobAnswer']
export type SearchMatch = components['schemas']['SearchMatch']
type FavouriteAnswer = components['schemas']['FavouriteAnswer']

const LIST_POLL_MS = 5000
const JOB_POLL_MS = 2000
const MOST_RETRIES = 3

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

/** A company's status, polled while a job waits; when its jobs end, its page is read again. */
export function useCompany(ticker: string) {
  const client = useQueryClient()
  const company = useQuery({
    queryKey: ['company', ticker],
    queryFn: () => request<CompanyStatus>('GET', `/companies/${encodeURIComponent(ticker)}`),
    refetchInterval: (query) => (query.state.data?.jobs.some(isWaiting) ? JOB_POLL_MS : false),
    // An unknown ticker stays unknown, so its sentence shows at once.
    retry: (failures, error) => !(error instanceof ApiError && error.status === 404) && failures < MOST_RETRIES,
  })
  const waiting = company.data?.jobs.some(isWaiting) ?? false
  const wasWaiting = useRef(false)

  useEffect(() => {
    if (wasWaiting.current && !waiting) {
      client.invalidateQueries({ queryKey: ['layout', ticker] })
      client.invalidateQueries({ queryKey: ['panel-data', ticker] })
    }
    wasWaiting.current = waiting
  }, [waiting, ticker, client])

  return company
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

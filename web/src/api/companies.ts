import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'

import { request } from './client.ts'
import type { components } from './schema'

export type CompanyEntry = components['schemas']['CompanyEntry']
export type CompanyStatus = components['schemas']['CompanyStatus']
export type Job = components['schemas']['JobAnswer']
export type SearchMatch = components['schemas']['SearchMatch']
type FavouriteAnswer = components['schemas']['FavouriteAnswer']
type PeerAnswer = components['schemas']['PeerAnswer']
// The route that reads a table declares no answer model; see collection/usecases/read.py.
type PeerLinks = { rows: { ticker: string; peer: string }[] }

const LIST_POLL_MS = 5000
const JOB_POLL_MS = 2000
const MOST_PEERS = 200

const COMPANIES = ['companies']

const COLLECTING_KINDS = ['load_company', 'refresh_company']

export const isWaiting = (job: Job) => job.status === 'queued' || job.status === 'running'

/** A waiting load or refresh, which changes the company's figures; an agent run goes on beside it. */
export const isCollecting = (job: Job) => isWaiting(job) && COLLECTING_KINDS.includes(job.kind)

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

/** A company's status, polled while a job waits; when a load or refresh ends, its page is read again. */
export function useCompany(ticker: string) {
  const client = useQueryClient()
  const company = useQuery({
    queryKey: ['company', ticker],
    queryFn: () => request<CompanyStatus>('GET', `/companies/${encodeURIComponent(ticker)}`),
    refetchInterval: (query) => (query.state.data?.jobs.some(isWaiting) ? JOB_POLL_MS : false),
  })
  const collecting = company.data?.jobs.some(isCollecting) ?? false
  const wasCollecting = useRef(false)

  useEffect(() => {
    if (wasCollecting.current && !collecting) {
      client.invalidateQueries({ queryKey: ['market', ticker] })
      client.invalidateQueries({ queryKey: ['layout', ticker] })
      client.invalidateQueries({ queryKey: ['panel-data', ticker] })
      client.invalidateQueries({ queryKey: ['explain', ticker] })
      client.invalidateQueries({ queryKey: ['quarter-update', ticker] })
    }
    wasCollecting.current = collecting
  }, [collecting, ticker, client])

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
    // Not waited for: the job is polled while the list is still being read.
    onSuccess: () => void client.invalidateQueries({ queryKey: COMPANIES }),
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

const peerPath = (ticker: string, peer: string) =>
  `/companies/${encodeURIComponent(ticker)}/peers/${encodeURIComponent(peer)}`

/** Asks for the company's data again; the job shows in its status at once, which then polls until it ends. */
export function useRequestRefresh(ticker: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => request<Job>('POST', `/companies/${encodeURIComponent(ticker)}/refresh`),
    onSuccess: async (job) => {
      // A status read that began before the request would not list the job.
      await client.cancelQueries({ queryKey: ['company', ticker] })
      client.setQueryData<CompanyStatus>(['company', ticker], (company) =>
        company && { ...company, jobs: [...company.jobs.filter((other) => other.id !== job.id), job] },
      )
    },
  })
}

export function usePeers(ticker: string) {
  return useQuery({
    queryKey: ['peers', ticker],
    queryFn: async () => {
      const path = `/tables/peer_links?ticker=${encodeURIComponent(ticker)}&limit=${MOST_PEERS}`
      return (await request<PeerLinks>('GET', path)).rows.map((row) => row.peer)
    },
  })
}

export function useAddPeer(ticker: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (peer: string) => request<PeerAnswer>('PUT', peerPath(ticker, peer)),
    onSuccess: ({ job }) => {
      client.invalidateQueries({ queryKey: ['peers', ticker] })
      client.invalidateQueries({ queryKey: ['explain', ticker] })
      // A peer still to be loaded changes the panels only when its job ends.
      if (!job) client.invalidateQueries({ queryKey: ['panel-data', ticker] })
    },
  })
}

export function useRemovePeer(ticker: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (peer: string) => request<PeerAnswer>('DELETE', peerPath(ticker, peer)),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ['peers', ticker] })
      client.invalidateQueries({ queryKey: ['panel-data', ticker] })
      client.invalidateQueries({ queryKey: ['explain', ticker] })
    },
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

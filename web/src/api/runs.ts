import { useInfiniteQuery, useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'

import { ApiError, request, retryUnlessUnknown } from './client.ts'
import type { components } from './schema'

type Schemas = components['schemas']
type RunList = Schemas['RunList']

export type Run = Schemas['Run']

const POLL_MS = 5000
const PAGE = 20
const MOST_ACTIVE = 100

const RUNS = ['runs']
const runKey = (runId: number | undefined) => ['run', runId]

export const isActive = (run: Run) => run.status === 'queued' || run.status === 'running'

export const runsRefetchInterval = (runs: Run[] | undefined) => (runs?.some(isActive) ? POLL_MS : false)

export function useRun(runId: number | undefined) {
  return useQuery({
    queryKey: runKey(runId),
    queryFn: () => request<Run>('GET', `/runs/${runId}`),
    enabled: runId !== undefined,
    retry: retryUnlessUnknown,
  })
}

const listed = (pages: RunList[]) => pages.flatMap((page) => page.runs)

/** The list's pages as one, without the runs that a newer run pushed onto a second page. */
const withoutRepeats = (pages: RunList[]) => [...new Map(listed(pages).map((run) => [run.id, run])).values()]

export function useRuns() {
  return useInfiniteQuery({
    queryKey: [...RUNS, 'list'],
    queryFn: ({ pageParam }) => request<RunList>('GET', `/runs?limit=${PAGE}&offset=${pageParam}`),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => (last.more > 0 ? listed(pages).length : undefined),
    select: ({ pages }) => withoutRepeats(pages),
    refetchInterval: (query) => runsRefetchInterval(query.state.data && listed(query.state.data.pages)),
  })
}

/** The waiting and working runs, of every company or of one, from one read that all callers share. */
export function useActiveRuns(ticker?: string) {
  return useQuery({
    queryKey: [...RUNS, 'active'],
    queryFn: () => request<RunList>('GET', `/runs?active=true&limit=${MOST_ACTIVE}`),
    select: ({ runs }) => runs.filter((run) => ticker === undefined || run.company === ticker),
    refetchInterval: POLL_MS,
  })
}

export function useLastRun(ticker: string, kind: string) {
  return useQuery({
    queryKey: [...RUNS, 'last', ticker, kind],
    queryFn: () => {
      const filter = new URLSearchParams({ company: ticker, kind, limit: '1' })
      return request<RunList>('GET', `/runs?${filter}`)
    },
    select: ({ runs }): Run | null => runs[0] ?? null,
  })
}

export function useRunKinds() {
  return useQuery({
    queryKey: ['run-kinds'],
    queryFn: () => request<Schemas['RunKindList']>('GET', '/run-kinds'),
  })
}

async function keepAnswer(client: QueryClient, run: Run) {
  // A read that began before the request would bring the state before it back.
  await client.cancelQueries({ queryKey: runKey(run.id) })
  client.setQueryData(runKey(run.id), run)
  client.invalidateQueries({ queryKey: RUNS })
  client.invalidateQueries({ queryKey: ['company', run.company] })
}

export function useStartRun() {
  const client = useQueryClient()
  return useMutation<Run, ApiError, { kind: string; company: string; request: object; budget_usd?: number }>({
    mutationFn: (start) => request<Run>('POST', '/runs', start),
    onSuccess: (run) => keepAnswer(client, run),
  })
}

export function useCancelRun() {
  const client = useQueryClient()
  return useMutation<Run, ApiError, number>({
    mutationFn: (runId) => request<Run>('POST', `/runs/${runId}/cancel`),
    onSuccess: (run) => keepAnswer(client, run),
  })
}

/** Takes up an ended run where it stopped; `budget_usd` is a further amount, which a run at its budget needs. */
export function useContinueRun() {
  const client = useQueryClient()
  return useMutation<Run, ApiError, { runId: number; budget_usd?: number }>({
    mutationFn: ({ runId, budget_usd }) => request<Run>('POST', `/runs/${runId}/continue`, { budget_usd }),
    onSuccess: (run) => keepAnswer(client, run),
  })
}

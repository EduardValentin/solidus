import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query'

import { ApiError, request } from './client.ts'
import type { components } from './schema'

export type Projection = components['schemas']['ProjectionAnswer']
export type ProjectionCase = Projection['cases'][number]
export type CaseName = ProjectionCase['case']
export type ProjectionTracking = components['schemas']['ProjectionTrackingAnswer']
export type ProjectionList = components['schemas']['ProjectionListAnswer']
export type Verdict = components['schemas']['Verdict']

export type ProjectionFilters = {
  query?: string
  case?: CaseName
  status?: string
  min_return_pct?: number
  limit?: number
}

export type ValueEdit = { case: CaseName; node: string; fiscal_year: number; value: number }

const MOST_RETRIES = 3

const projectionKey = (ticker: string) => ['projection', ticker]
const trackingKey = (ticker: string) => ['projection-tracking', ticker]
export const verdictKey = (ticker: string) => ['verdict', ticker]

/** Has a changed projection read again, with its tracking and the verdict, which shows its returns. */
export function invalidateProjection(client: QueryClient, ticker: string) {
  for (const key of [projectionKey, trackingKey, verdictKey]) client.invalidateQueries({ queryKey: key(ticker) })
}

const projectionPath = (ticker: string) => `/companies/${encodeURIComponent(ticker)}/projection`

/** The service refused the value and says why; anything else, FastAPI's own 422 included, is a failure. */
export const isRefusal = (error: unknown): error is ApiError =>
  error instanceof ApiError && error.status === 422 && error.reasons.length > 0

export function useProjection(ticker: string) {
  return useQuery({
    queryKey: projectionKey(ticker),
    queryFn: () => request<Projection>('GET', projectionPath(ticker)),
    // A company with no projection stays without one, so the page says so at once.
    retry: (failures, error) => !(error instanceof ApiError && error.status === 404) && failures < MOST_RETRIES,
  })
}

export function useProjectionTracking(ticker: string, enabled = true) {
  return useQuery({
    queryKey: trackingKey(ticker),
    queryFn: () => request<ProjectionTracking>('GET', `${projectionPath(ticker)}/tracking`),
    enabled,
  })
}

export function useVerdict(ticker: string) {
  return useQuery({
    queryKey: verdictKey(ticker),
    queryFn: () => request<Verdict>('GET', `/companies/${encodeURIComponent(ticker)}/verdict`),
  })
}

export function useSetProjectionValue(ticker: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ case: name, ...entry }: ValueEdit) =>
      request<Projection>('PUT', `${projectionPath(ticker)}/cases/${name}/values`, { values: [entry] }),
    onSuccess: (projection) => {
      client.setQueryData(projectionKey(ticker), projection)
      invalidateProjection(client, ticker)
    },
  })
}

function listPath(filters: ProjectionFilters, offset: number) {
  const given = Object.entries(filters).filter(([, value]) => value !== undefined && value !== '')
  const search = new URLSearchParams(given.map(([name, value]) => [name, String(value)]))
  search.set('offset', String(offset))
  return `/projections?${search}`
}

export function useProjections(filters: ProjectionFilters) {
  return useInfiniteQuery({
    queryKey: ['projections', filters],
    queryFn: ({ pageParam }) => request<ProjectionList>('GET', listPath(filters, pageParam)),
    initialPageParam: 0,
    getNextPageParam: (last, pages) =>
      last.more > 0 ? pages.reduce((read, page) => read + page.projections.length, 0) : undefined,
    placeholderData: keepPreviousData,
  })
}

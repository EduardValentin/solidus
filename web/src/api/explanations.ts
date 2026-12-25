import { useQuery } from '@tanstack/react-query'

import { request, retryUnlessUnknown } from './client.ts'
import type { components } from './schema'

type Schemas = components['schemas']

export type FigureExplanation = Schemas['ExplainedFigure']
export type TermEntry = Schemas['ListedEntry']

const MOST = 200
const KEPT_FOR_THE_SESSION = { staleTime: Infinity, gcTime: Infinity, retry: retryUnlessUnknown }

export function useExplainFigure(
  ticker: string,
  figure: { source: string; name: string },
  periodType: string,
  enabled: boolean,
) {
  return useQuery({
    queryKey: ['explain', ticker, figure.source, figure.name, periodType],
    queryFn: () => {
      const query = new URLSearchParams({ source: figure.source, name: figure.name, period_type: periodType })
      return request<FigureExplanation>('GET', `/companies/${encodeURIComponent(ticker)}/figures/explain?${query}`)
    },
    enabled,
    ...KEPT_FOR_THE_SESSION,
  })
}

export function useExplanations(kind: string, enabled: boolean) {
  return useQuery({
    queryKey: ['explanations', kind],
    queryFn: () => {
      const query = new URLSearchParams({ kind, limit: String(MOST) })
      return request<Schemas['ExplanationList']>('GET', `/explanations?${query}`)
    },
    enabled,
    ...KEPT_FOR_THE_SESSION,
  })
}

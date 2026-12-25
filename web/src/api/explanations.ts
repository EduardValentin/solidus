import { useQuery } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'

type Schemas = components['schemas']

export type FigureExplanation = Schemas['ExplainedFigure']
export type TermEntry = Schemas['ListedEntry']

const MOST = 200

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
    staleTime: Infinity,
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
    staleTime: Infinity,
  })
}

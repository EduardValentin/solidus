import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError, request } from './client.ts'
import type { components } from './schema'

type Schemas = components['schemas']

export type ResearchItem = Schemas['ResearchItem']
export type JudgmentItem = ResearchItem & { kind: 'judgment' }
export type SectionItem = ResearchItem & { kind: 'section' }
export type Research = Pick<Schemas['ResearchList'], 'latest' | 'items'>

const MOST_ITEMS = 100

const researchKey = (ticker: string) => ['research', ticker]
const researchPath = (ticker: string) => `/companies/${encodeURIComponent(ticker)}`

/** A company's research with every item's text, in the catalogue's order. */
export function useResearch(ticker: string) {
  return useQuery({
    queryKey: researchKey(ticker),
    queryFn: () =>
      request<Schemas['ResearchList']>('GET', `${researchPath(ticker)}/research?include_text=true&limit=${MOST_ITEMS}`),
    select: ({ latest, items }): Research => ({ latest, items }),
  })
}

export function useConfirmJudgment() {
  const client = useQueryClient()
  return useMutation<Schemas['ConfirmedJudgment'], ApiError, { ticker: string; target: string }>({
    mutationFn: ({ ticker, target }) =>
      request<Schemas['ConfirmedJudgment']>('POST', `${researchPath(ticker)}/judgments/confirm`, { target }),
    onSuccess: (_, { ticker }) => {
      void client.invalidateQueries({ queryKey: ['quarter-update', ticker] })
      return client.invalidateQueries({ queryKey: researchKey(ticker) })
    },
  })
}

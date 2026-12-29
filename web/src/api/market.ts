import { useQueries, useQuery } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'

export type PriceHistory = {
  days: string[]
  close: number[]
  change_pct: number | null
  performance?: Record<string, { start: number; change_pct: number }>
  low: number
  high: number
  averages: Record<string, (number | null)[]>
}
type Snapshot = { source: string; history: PriceHistory }
export type Indicator = { address: components['schemas']['FigureRequest']; label: string; unit: string }
type Series = Indicator & { points: { period_end: string | null; value: number | null }[] }

export function usePrices(ticker: string) {
  return useQuery({
    queryKey: ['market', ticker, 'prices'],
    queryFn: async () => {
      const result = await request<{ rows: Snapshot[] }>(
        'GET',
        '/tables/price_history?' + new URLSearchParams({ ticker }),
      )
      return result.rows[0] ?? null
    },
  })
}

export function useIndicators(ticker: string) {
  return useQuery({
    queryKey: ['market', ticker, 'indicators'],
    queryFn: () => request<Indicator[]>('GET', '/companies/' + encodeURIComponent(ticker) + '/figures'),
  })
}

function seriesQuery(address: Indicator['address']) {
  return {
    queryKey: ['market', address.company, address],
    queryFn: () => request<Series>('POST', '/figures/resolve', address),
  }
}

export function useSeries(address: Indicator['address']) {
  return useQuery(seriesQuery(address))
}

export function useIndicatorsData(selected: Indicator[]) {
  return useQueries({ queries: selected.map((item) => seriesQuery(item.address)) })
}

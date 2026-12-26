import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useMemo } from 'react'

import { calendarDay } from '../ui/format.ts'

import { ApiError, request } from './client.ts'
import type { components } from './schema'

type Schemas = components['schemas']

export type ResearchItem = Schemas['ResearchItem']
export type JudgmentItem = ResearchItem & { kind: 'judgment' }
export type SectionItem = ResearchItem & { kind: 'section' }
export type Research = Pick<Schemas['ResearchList'], 'latest' | 'items'>

const MOST_ITEMS = 100

/** The newest quarters whose calls a research run writes. */
const CALLS_A_RUN_WRITES = 8

const researchKey = (ticker: string) => ['research', ticker]
const researchPath = (ticker: string) => `/companies/${encodeURIComponent(ticker)}`

/** The service lists a call for every quarter ever reported; the old ones nothing writes are left out. */
function writableOrWritten(items: ResearchItem[]) {
  const newest = items
    .filter(isCall)
    .map(({ item }) => item)
    .toSorted((first, second) => second.localeCompare(first))
  const left = new Set(newest.slice(CALLS_A_RUN_WRITES))
  return items.filter(({ item, state }) => state !== 'missing' || !left.has(item))
}

export const isCall = ({ item }: ResearchItem) => item.startsWith('section:calls/')

const A_DATE = /^\d{4}-\d{2}-\d{2}$/

/** The fiscal quarter that ends on each day, as the company names it, read from its quarterly revenue. */
function useQuarterNames(ticker: string, enabled: boolean) {
  return useQuery({
    queryKey: [...researchKey(ticker), 'quarter-names'],
    queryFn: () =>
      request<{ points: { fiscal_year: number; fiscal_quarter: number; period_end: string | null }[] }>(
        'POST',
        '/figures/resolve',
        { company: ticker, source: 'line_item', name: 'revenue', period_type: 'Q' },
      ),
    select: ({ points }) =>
      new Map(points.map((point) => [point.period_end, `FY${point.fiscal_year} Q${point.fiscal_quarter}`])),
    enabled,
  })
}

/** What an item rests on in words: the service dates it, and the company names its quarters. */
export function useInQuarters(ticker: string, restsOn: (string | null | undefined)[]) {
  const { data: names } = useQuarterNames(ticker, restsOn.some((each) => A_DATE.test(each ?? '')))
  return useCallback(
    <Value extends string | null | undefined>(value: Value) =>
      value && A_DATE.test(value) ? (names?.get(value) ?? `quarter ended ${calendarDay(value)}`) : value,
    [names],
  )
}

/** A company's research with every item's text, in the catalogue's order, each period in words. */
export function useResearch(ticker: string) {
  const research = useQuery({
    queryKey: researchKey(ticker),
    queryFn: () =>
      request<Schemas['ResearchList']>('GET', `${researchPath(ticker)}/research?include_text=true&limit=${MOST_ITEMS}`),
    select: ({ latest, items }): Research => ({ latest, items: writableOrWritten(items) }),
  })
  const inWords = useInQuarters(ticker, research.data?.items.map((item) => item.rests_on) ?? [])
  const data = useMemo(
    () =>
      research.data && {
        ...research.data,
        items: research.data.items.map((item) => ({ ...item, rests_on: inWords(item.rests_on) })),
      },
    [research.data, inWords],
  )
  return { ...research, data }
}

type ListedFigure = { address: { source: string; name: string; period_type: string }; label: string }

/** The label of each of a company's figures, by its address written `source:name:period_type`. */
export function useFigureLabels(ticker: string, enabled: boolean) {
  return useQuery({
    queryKey: [...researchKey(ticker), 'figure-labels'],
    queryFn: () => request<ListedFigure[]>('GET', `${researchPath(ticker)}/figures`),
    select: (figures) =>
      new Map(figures.map(({ address, label }) => [`${address.source}:${address.name}:${address.period_type}`, label])),
    enabled,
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

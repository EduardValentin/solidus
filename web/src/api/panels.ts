import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { request } from './client.ts'
import type { components } from './schema'

type Schemas = components['schemas']
type Named<T> = T & { type: string; title: string }
type LayoutAnswer = Schemas['LayoutAnswer']

export type Level = Schemas['PanelAnswer']['level']
export type PeriodType = 'FY' | 'Q'
export type Panel = Schemas['PanelAnswer'] | Named<Schemas['BrokenPanelAnswer']>
export type Layout = Omit<LayoutAnswer, 'panels'> & { panels: Panel[] }
export type PanelData = Named<Schemas['PanelDataAnswer']>
export type PanelSeries = Schemas['SeriesData']
export type TableData = Schemas['Table']
export type PanelChange = { panel_id: number; level?: Level | null; title?: string | null; hidden?: boolean }
export type Arrangement = { order?: number[]; panels?: PanelChange[]; reset?: boolean }

const MOST = 200

const layoutKey = (ticker: string) => ['layout', ticker]
const layoutPath = (ticker: string) => `/companies/${encodeURIComponent(ticker)}/layout`

// Saves of one company run in order, so a late answer cannot undo a newer one.
const saveScope = (ticker: string) => ({ id: `layout-${ticker}` })

const named = <T extends { type: unknown; title: unknown }>(answer: T, fallback: string): Named<T> => ({
  ...answer,
  type: String(answer.type ?? ''),
  title: String(answer.title ?? fallback),
})

/** A layout, or a template, whose every panel has a type and a title. */
export const namedPanels = <T extends Pick<LayoutAnswer, 'panels'>>(answer: T): Omit<T, 'panels'> & { panels: Panel[] } => ({
  ...answer,
  panels: answer.panels.map((panel) => named(panel, panel.key) as Panel),
})

export function useLayout(ticker: string) {
  return useQuery({
    queryKey: layoutKey(ticker),
    queryFn: () => request<LayoutAnswer>('GET', `${layoutPath(ticker)}?limit=${MOST}`),
    select: namedPanels,
  })
}

/** One panel's data. A panel whose answer ignores the period switch is not asked again when it changes. */
export function usePanelData(ticker: string, panelId: number, periodType: PeriodType) {
  const [kept, setKept] = useState<PeriodType | null>(null)
  const asked = kept ?? periodType
  const query = useQuery({
    queryKey: ['panel-data', ticker, panelId, asked],
    queryFn: async () => {
      const path = `/companies/${encodeURIComponent(ticker)}/panels/${panelId}/data`
      const answer = await request<Schemas['PanelDataAnswer']>('GET', `${path}?period_type=${asked}&limit=${MOST}`)
      return named(answer, '')
    },
  })
  if (kept === null && query.data?.follows_period_switch === false) setKept(asked)
  return query
}

export function useArrangeLayout(ticker: string) {
  const client = useQueryClient()
  return useMutation({
    scope: saveScope(ticker),
    mutationFn: (arrangement: Arrangement) => request<LayoutAnswer>('PUT', layoutPath(ticker), arrangement),
    onSuccess: (layout) => client.setQueryData(layoutKey(ticker), layout),
  })
}

/**
 * Reads again what a change to a template can change: the list, any template and the page of any company.
 * A `deleted` template is not asked for, as the service no longer has it.
 */
export const refreshTemplatesAndPages = (client: QueryClient, deleted?: number) =>
  client.invalidateQueries({
    predicate: ({ queryKey: [kind, id] }) =>
      kind === 'layout-templates' || kind === 'layout' || (kind === 'layout-template' && id !== deleted),
  })

/** Deletes one panel of the company's page. A template's panel goes from every page that follows the template. */
export function useRemovePanel(ticker: string) {
  const client = useQueryClient()
  return useMutation({
    scope: saveScope(ticker),
    mutationFn: (panelId: number) =>
      request<Schemas['RemovedAnswer']>('DELETE', `/companies/${encodeURIComponent(ticker)}/panels/${panelId}`),
    onSuccess: () => refreshTemplatesAndPages(client),
  })
}

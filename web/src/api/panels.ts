import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'

type Schemas = components['schemas']
type Named<T> = T & { type: string; title: string }
type LayoutAnswer = Schemas['LayoutAnswer']

export type Level = Schemas['PanelAnswer']['level']
export type PeriodType = 'FY' | 'Q'
export type Panel = Schemas['PanelAnswer'] | Named<Schemas['BrokenPanelAnswer']>
export type Tab = Schemas['TabName']['key']
export type Basis = Schemas['PanelAnswer']['basis']
export type Layout = Omit<LayoutAnswer, 'panels'> & { panels: Panel[] }
export type PanelData = Named<Schemas['PanelDataAnswer']>
export type PanelSeries = Schemas['SeriesData']
export type TableData = Schemas['Table']
export type PanelLine = Schemas['PanelLine']
export type PanelChange = {
  panel_id: number
  level?: Level | null
  title?: string | null
  tab?: Tab | null
  hidden?: boolean
}
export type Arrangement = { order?: number[]; panels?: PanelChange[]; reset?: boolean }

const MOST = 200
const MOST_LINES = 1000

const layoutKey = (ticker: string) => ['layout', ticker]
// Under the layout's key, so that what reads the layout again reads the lines again.
const linesKey = (ticker: string) => [...layoutKey(ticker), 'lines']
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

/** What the page names, for finding a figure: read only when asked for. */
export function usePanelLines(ticker: string) {
  return useQuery({
    enabled: !!ticker,
    queryKey: linesKey(ticker),
    queryFn: () => request<Schemas['PanelLinesAnswer']>('GET', `${layoutPath(ticker)}/lines?limit=${MOST_LINES}`),
  })
}

/** One panel's data, kept for the session. Only a panel that follows the period switch is asked for quarters. */
export function usePanelData(ticker: string, { id, basis }: Pick<Panel, 'id' | 'basis'>, periodType: PeriodType) {
  const asked = basis === 'switches' ? periodType : 'FY'
  return useQuery({
    queryKey: ['panel-data', ticker, id, asked],
    gcTime: Infinity,
    queryFn: async () => {
      const path = `/companies/${encodeURIComponent(ticker)}/panels/${id}/data`
      const answer = await request<Schemas['PanelDataAnswer']>('GET', `${path}?period_type=${asked}&limit=${MOST}`)
      return named(answer, '')
    },
  })
}

export function useArrangeLayout(ticker: string) {
  const client = useQueryClient()
  return useMutation({
    scope: saveScope(ticker),
    mutationFn: (arrangement: Arrangement) => request<LayoutAnswer>('PUT', layoutPath(ticker), arrangement),
    onSuccess: (layout) => {
      client.setQueryData(layoutKey(ticker), layout)
      client.invalidateQueries({ queryKey: linesKey(ticker) })
    },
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

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { useArrangeLayout, useLayout, usePanelData, useRemovePanel } from './panels.ts'

const layout = { company: 'NKE', panels: [{ id: 7, key: 'revenue', type: 'line', title: null }] }

function setup<T>(hook: () => T, answer: unknown) {
  const client = new QueryClient()
  const fetched = vi.fn(async () => Response.json(answer))
  vi.stubGlobal('fetch', fetched)
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { ...renderHook(hook, { wrapper }), client, fetched }
}

describe('panels', () => {
  it('reads every panel of the layout and names one without a title by its key', async () => {
    const { result, fetched } = setup(() => useLayout('NKE'), layout)

    await waitFor(() => expect(result.current.data?.panels[0].title).toBe('revenue'))
    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/layout?limit=200', expect.anything())
  })

  it('reads one panel with its own key and every period', async () => {
    const { result, client, fetched } = setup(() => usePanelData('NKE', { id: 7, basis: 'switches' }, 'Q'), { type: 'line', title: 'Revenue' })

    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/panels/7/data?period_type=Q&limit=200', expect.anything())
    expect(client.getQueryData(['panel-data', 'NKE', 7, 'Q'])).toEqual({ type: 'line', title: 'Revenue' })
  })

  it.each(['annual', 'quarterly', 'as_filed', 'trades', null] as const)(
    'does not ask a panel for quarters when its basis is %s',
    async (basis) => {
      const { result, fetched } = setup(() => usePanelData('NKE', { id: 7, basis }, 'Q'), { type: 'line', title: 'Revenue' })

      await waitFor(() => expect(result.current.isSuccess).toBe(true))
      expect(fetched).toHaveBeenCalledExactlyOnceWith(expect.stringContaining('period_type=FY'), expect.anything())
    },
  )

  it('saves an arrangement and keeps the layout the service returns', async () => {
    const { result, client, fetched } = setup(() => useArrangeLayout('NKE'), layout)

    await act(() => result.current.mutateAsync({ order: [7], panels: [{ panel_id: 7, level: 'all_data' }] }))

    expect(fetched).toHaveBeenCalledWith(
      '/api/companies/NKE/layout',
      expect.objectContaining({ method: 'PUT', body: '{"order":[7],"panels":[{"panel_id":7,"level":"all_data"}]}' }),
    )
    expect(client.getQueryData(['layout', 'NKE'])).toEqual(layout)
  })

  it('asks for the lines again after an arrangement', async () => {
    const { result, client } = setup(() => useArrangeLayout('NKE'), layout)
    client.setQueryData(['layout', 'NKE', 'lines'], { lines: [] })

    await act(() => result.current.mutateAsync({ order: [7] }))

    expect(client.getQueryState(['layout', 'NKE', 'lines'])?.isInvalidated).toBe(true)
  })

  it('removes a panel and asks for the layout again', async () => {
    const { result, client, fetched } = setup(() => useRemovePanel('NKE'), { id: 7, removed: true })
    client.setQueryData(['layout', 'NKE'], layout)
    // The panel may be a template's, which every company that follows it loses.
    const others = [['layout', 'DECK'], ['layout-template', 1], ['layout-templates']]
    for (const key of others) client.setQueryData(key, {})

    await act(() => result.current.mutateAsync(7))

    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/panels/7', { method: 'DELETE' })
    expect(client.getQueryState(['layout', 'NKE'])?.isInvalidated).toBe(true)
    for (const key of others) expect(client.getQueryState(key)?.isInvalidated).toBe(true)
  })
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { useArrangeLayout, useLayout, usePanelData } from './panels.ts'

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
    const { result, client, fetched } = setup(() => usePanelData('NKE', 7, 'Q'), { type: 'line', title: 'Revenue' })

    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/panels/7/data?period_type=Q&limit=200', expect.anything())
    expect(client.getQueryData(['panel-data', 'NKE', 7, 'Q'])).toEqual({ type: 'line', title: 'Revenue' })
  })

  it('saves levels and keeps the layout the service returns', async () => {
    const { result, client, fetched } = setup(() => useArrangeLayout('NKE'), layout)

    await act(() => result.current.mutateAsync([{ panel_id: 7, level: 'all_data' }]))

    expect(fetched).toHaveBeenCalledWith(
      '/api/companies/NKE/layout',
      expect.objectContaining({ method: 'PUT', body: '{"panels":[{"panel_id":7,"level":"all_data"}]}' }),
    )
    expect(client.getQueryData(['layout', 'NKE'])).toEqual(layout)
  })
})

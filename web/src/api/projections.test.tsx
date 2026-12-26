import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { serve } from '../testing.tsx'
import { isRefusal, useProjections, useSetProjectionValue, type ProjectionFilters } from './projections.ts'

const EDIT = { case: 'base', node: 'growth', fiscal_year: 2027, value: -4 } as const

function setup<T, P>(hook: (props: P) => T, initialProps?: P) {
  const client = new QueryClient()
  const invalidated = vi.spyOn(client, 'invalidateQueries')
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { client, invalidated, ...renderHook(hook, { wrapper, initialProps }) }
}

const refused = (status: number, body: object) => serve(() => Response.json(body, { status }))

async function failureOfSaving() {
  const { result } = setup(() => useSetProjectionValue('NKE'))
  return act(() => result.current.mutateAsync(EDIT).catch((error: unknown) => error))
}

describe('projections', () => {
  it('saves one entry, keeps the answer and reads the projection, its tracking and the verdict again', async () => {
    const fetched = serve(() => ({ company: 'NKE' }))
    const { result, client, invalidated } = setup(() => useSetProjectionValue('NKE'))

    await act(() => result.current.mutateAsync(EDIT))

    expect(fetched).toHaveBeenCalledWith(
      '/api/companies/NKE/projection/cases/base/values',
      expect.objectContaining({ method: 'PUT', body: '{"values":[{"node":"growth","fiscal_year":2027,"value":-4}]}' }),
    )
    expect(client.getQueryData(['projection', 'NKE'])).toEqual({ company: 'NKE' })
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['projection', 'NKE'] })
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['projection-tracking', 'NKE'] })
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['verdict', 'NKE'] })
  })

  it('a 422 carries its reasons', async () => {
    refused(422, { error: 'not saved', reasons: ['growth must be above -100'] })

    const failure = await failureOfSaving()

    expect(isRefusal(failure) && failure.reasons).toEqual(['growth must be above -100'])
  })

  it('a 500 is a failure', async () => {
    refused(500, { error: 'broken' })

    expect(isRefusal(await failureOfSaving())).toBe(false)
  })

  it('takes a 422 without reasons for a failure', async () => {
    refused(422, { detail: [] })

    expect(isRefusal(await failureOfSaving())).toBe(false)
  })

  it('loads the next page from the number of rows read, and leaves empty filters out', async () => {
    const fetched = serve((_method, url) => ({
      projections: url.includes('offset=0') ? [{ company: 'NKE' }, { company: 'LULU' }] : [{ company: 'DECK' }],
      more: url.includes('offset=0') ? 1 : 0,
      total: 3,
      rule: '',
    }))
    const filters: ProjectionFilters = { query: '', case: 'bear', status: undefined, min_return_pct: 0, limit: 2 }
    const { result } = setup(() => useProjections(filters))
    await waitFor(() => expect(result.current.hasNextPage).toBe(true))

    await act(() => result.current.fetchNextPage())

    await waitFor(() => expect(result.current.data?.pages).toHaveLength(2))
    expect(result.current.hasNextPage).toBe(false)
    expect(fetched.mock.calls.map(([url]) => url)).toEqual([
      '/api/projections?case=bear&min_return_pct=0&limit=2&offset=0',
      '/api/projections?case=bear&min_return_pct=0&limit=2&offset=2',
    ])
  })

  it('keeps the rows on screen while a changed filter loads', async () => {
    serve((_method, url) =>
      url.includes('query=') ? new Promise(() => {}) : { projections: [], more: 0, total: 7, rule: '' },
    )
    const { result, rerender } = setup((filters: ProjectionFilters) => useProjections(filters), {})
    await waitFor(() => expect(result.current.isSuccess).toBe(true))

    rerender({ query: 'nk' })

    expect(result.current.isPlaceholderData).toBe(true)
    expect(result.current.data?.pages[0].total).toBe(7)
  })
})

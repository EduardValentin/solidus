import { QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'

import {
  jobRefetchInterval,
  listRefetchInterval,
  useAddPeer,
  useCompanies,
  useCompany,
  useCompanySearch,
  useRemovePeer,
  useRequestLoad,
  useSetFavourite,
  type CompanyEntry,
  type Job,
} from './companies.ts'
import { createQueryClient } from './queryClient.ts'

const job = (status: string) => ({ id: 1, kind: 'load_company', status }) as Job
const entry = (...jobs: Job[]) => ({ ticker: 'NKE', jobs }) as CompanyEntry

function setup<T>(hook: () => T, answer: () => Response | Promise<Response> = () => new Response('{}')) {
  const client = createQueryClient()
  const invalidated = vi.spyOn(client, 'invalidateQueries')
  const fetched = vi.fn(async () => answer())
  vi.stubGlobal('fetch', fetched)
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { ...renderHook(hook, { wrapper }), fetched, invalidated }
}

describe('companies', () => {
  it('refetches the list every 5 seconds only while a row has a waiting job', () => {
    expect(listRefetchInterval([entry(), entry(job('queued'))])).toBe(5000)
    expect(listRefetchInterval([entry(job('running'))])).toBe(5000)
    expect(listRefetchInterval([entry()])).toBe(false)
    expect(listRefetchInterval(undefined)).toBe(false)
  })

  it('polls a job every 2 seconds until it ends', () => {
    expect(jobRefetchInterval(job('queued'))).toBe(2000)
    expect(jobRefetchInterval(job('running'))).toBe(2000)
    expect(jobRefetchInterval(job('done'))).toBe(false)
    expect(jobRefetchInterval(job('failed'))).toBe(false)
  })

  it('searches only once something is typed', async () => {
    const blank = setup(() => useCompanySearch('  '))
    expect(blank.fetched).not.toHaveBeenCalled()

    const typed = setup(() => useCompanySearch('nik & co'))
    await waitFor(() => expect(typed.result.current.isSuccess).toBe(true))
    expect(typed.fetched).toHaveBeenCalledWith('/api/companies/search?query=nik%20%26%20co', expect.anything())
  })

  it('asks for a load and then refetches the companies', async () => {
    const { result, fetched, invalidated } = setup(useRequestLoad)

    await act(() => result.current.mutateAsync('NKE'))

    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/load', expect.objectContaining({ method: 'POST' }))
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['companies'] })
  })

  it('answers with the job without waiting for the companies to be read again', async () => {
    let asked = 0
    // The list, then the load, then the list once more, which never answers.
    const { result } = setup(
      () => ({ list: useCompanies(), load: useRequestLoad() }),
      () => (++asked === 3 ? new Promise<Response>(() => {}) : Response.json([])),
    )
    await waitFor(() => expect(result.current.list.isSuccess).toBe(true))

    await act(() => result.current.load.mutateAsync('NKE'))

    expect(asked).toBe(3)
  })

  it('saves a favourite and then refetches the companies', async () => {
    const { result, fetched, invalidated } = setup(useSetFavourite)

    await act(() => result.current.mutateAsync({ ticker: 'NKE', favourite: false }))

    expect(fetched).toHaveBeenCalledWith(
      '/api/companies/NKE/favourite',
      expect.objectContaining({ method: 'PUT', body: '{"favourite":false}' }),
    )
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['companies'] })
  })

  it('reads the layout and the panel data again when a load of the company ends', async () => {
    let jobs = [job('running')]
    const { result, invalidated } = setup(
      () => useCompany('NKE'),
      () => Response.json({ jobs }),
    )
    await waitFor(() => expect(result.current.data?.jobs).toHaveLength(1))
    expect(invalidated).not.toHaveBeenCalled()

    jobs = []
    await act(() => result.current.refetch())

    await waitFor(() => expect(invalidated).toHaveBeenCalledWith({ queryKey: ['layout', 'NKE'] }))
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['panel-data', 'NKE'] })
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['explain', 'NKE'] })
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['quarter-update', 'NKE'] })
  })

  it.each([
    ['added', useAddPeer],
    ['removed', useRemovePeer],
  ])('reads the explanations again when a peer is %s', async (_, hook) => {
    const { result, invalidated } = setup(() => hook('NKE'))

    await act(() => result.current.mutateAsync('DECK'))

    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['explain', 'NKE'] })
  })
})

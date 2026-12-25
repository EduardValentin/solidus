import { act, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { run } from '../features/runs/testing.ts'
import { notified, renderHookWithClient, serve } from '../testing.tsx'
import { ApiError } from './client.ts'
import {
  runsRefetchInterval,
  useActiveRuns,
  useCancelRun,
  useContinueRun,
  useLastRun,
  useRun,
  useRunKinds,
  useRuns,
  useStartRun,
} from './runs.ts'

describe('runs', () => {
  it('reads a run', async () => {
    const fetched = serve(() => run())
    const { result } = renderHookWithClient(() => useRun(7))

    await waitFor(() => expect(result.current.data).toEqual(run()))
    expect(fetched).toHaveBeenCalledWith('/api/runs/7', { method: 'GET' })
  })

  it('reads nothing without an id, and says at once that a run is unknown', async () => {
    const fetched = serve(() => Response.json({ error: 'there is no run 9' }, { status: 404 }))
    renderHookWithClient(() => useRun(undefined))
    expect(fetched).not.toHaveBeenCalled()

    const { result } = renderHookWithClient(() => useRun(9))
    await waitFor(() => expect(result.current.error?.message).toBe('there is no run 9'))
    expect(fetched).toHaveBeenCalledTimes(1)
  })

  it('starts a run and returns it', async () => {
    const queued = run({ status: 'queued' })
    const fetched = serve(() => queued)
    const { client, result } = renderHookWithClient(useStartRun)
    const invalidated = vi.spyOn(client, 'invalidateQueries')

    const started = await act(() =>
      result.current.mutateAsync({ kind: 'close_gaps', company: 'NKE', request: {}, budget_usd: 2 }),
    )

    expect(started).toEqual(queued)
    expect(fetched).toHaveBeenCalledWith(
      '/api/runs',
      expect.objectContaining({
        method: 'POST',
        body: '{"kind":"close_gaps","company":"NKE","request":{},"budget_usd":2}',
      }),
    )
    expect(client.getQueryData(['run', 7])).toEqual(queued)
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['runs'] })
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['company', 'NKE'] })
  })

  it('throws the reasons of a refused start', async () => {
    serve(() => Response.json({ error: 'the run was refused', reasons: ['NKE is not loaded'] }, { status: 422 }))
    const { result } = renderHookWithClient(useStartRun)

    await act(() =>
      expect(result.current.mutateAsync({ kind: 'close_gaps', company: 'NKE', request: {} })).rejects.toEqual(
        new ApiError(422, 'the run was refused', ['NKE is not loaded']),
      ),
    )
  })

  it('cancels a run, and continues one with a further amount or without', async () => {
    const fetched = serve(() => run())
    const { result } = renderHookWithClient(() => ({ cancel: useCancelRun(), goOn: useContinueRun() }))

    await act(() => result.current.cancel.mutateAsync(7))
    await act(() => result.current.goOn.mutateAsync({ runId: 7 }))
    await act(() => result.current.goOn.mutateAsync({ runId: 7, budget_usd: 1.5 }))

    expect(fetched.mock.calls.map(([url, init]) => [init?.method, url, init?.body])).toEqual([
      ['POST', '/api/runs/7/cancel', undefined],
      ['POST', '/api/runs/7/continue', '{}'],
      ['POST', '/api/runs/7/continue', '{"budget_usd":1.5}'],
    ])
  })

  it('keeps the answer of a continue over a read that began before it', async () => {
    let release = () => {}
    const stale = new Promise<void>((resolve) => (release = resolve))
    let reads = 0
    serve(async (method) => {
      if (method === 'POST') return run({ status: 'queued' })
      if (reads++ > 0) await stale
      return run({ status: 'failed' })
    })
    const { result } = renderHookWithClient(() => ({ run: useRun(7), goOn: useContinueRun() }))
    await waitFor(() => expect(result.current.run.data?.status).toBe('failed'))

    act(() => void result.current.run.refetch())
    await act(() => result.current.goOn.mutateAsync({ runId: 7 }))
    await act(async () => {
      release()
      await notified()
    })

    expect(result.current.run.data?.status).toBe('queued')
  })

  it('lists the working runs of one company', async () => {
    const fetched = serve(() => ({ runs: [run({ id: 9, company: 'LULU' }), run()], more: 0 }))
    const { result } = renderHookWithClient(() => ({ all: useActiveRuns(), nike: useActiveRuns('NKE') }))

    await waitFor(() => expect(result.current.nike.data?.map(({ id }) => id)).toEqual([7]))
    expect(result.current.all.data?.map(({ id }) => id)).toEqual([9, 7])
    expect(fetched.mock.calls.map(([url]) => url)).toEqual(['/api/runs?active=true&limit=100'])
  })

  it('returns the newest run of a kind or null', async () => {
    let runs = [run()]
    const fetched = serve(() => ({ runs, more: 3 }))
    const { result } = renderHookWithClient(() => useLastRun('NKE', 'close_gaps'))
    await waitFor(() => expect(result.current.data?.id).toBe(7))
    expect(fetched.mock.calls[0][0]).toBe('/api/runs?company=NKE&kind=close_gaps&limit=1')

    runs = []
    await act(() => result.current.refetch())
    await waitFor(() => expect(result.current.data).toBeNull())
  })

  it('adds older runs to the list and repeats none that a new run pushed down', async () => {
    const fetched = serve((_method, url) =>
      url.endsWith('offset=0')
        ? { runs: [run({ id: 5 }), run({ id: 4 })], more: 2 }
        : { runs: [run({ id: 4 }), run({ id: 3 })], more: 0 },
    )
    const { result } = renderHookWithClient(useRuns)
    await waitFor(() => expect(result.current.hasNextPage).toBe(true))

    await act(() => result.current.fetchNextPage())

    await waitFor(() => expect(result.current.data?.map(({ id }) => id)).toEqual([5, 4, 3]))
    expect(result.current.hasNextPage).toBe(false)
    expect(fetched.mock.calls.map(([url]) => url)).toEqual(['/api/runs?limit=20&offset=0', '/api/runs?limit=20&offset=2'])
  })

  it('reads the list again every 5 seconds only while a listed run is active', () => {
    expect(runsRefetchInterval([run({ status: 'failed' }), run({ status: 'queued' })])).toBe(5000)
    expect(runsRefetchInterval([run({ status: 'budget_reached' })])).toBe(false)
    expect(runsRefetchInterval(undefined)).toBe(false)
  })

  it('reads the kinds with their budgets', async () => {
    const kinds = { kinds: [{ kind: 'close_gaps', default_budget_usd: 3 }], budget_limit_usd: 50 }
    const fetched = serve(() => kinds)
    const { result } = renderHookWithClient(useRunKinds)

    await waitFor(() => expect(result.current.data).toEqual(kinds))
    expect(fetched.mock.calls[0][0]).toBe('/api/run-kinds')
  })
})

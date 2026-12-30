import { act, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { notified, renderHookWithClient, serve } from '../../testing.tsx'
import { run } from './testing.ts'
import { useRunEnded } from './useRunEnded.ts'

const failed = run({ status: 'failed' })

async function watching(first: Run) {
  serve(() => first)
  const onEnded = vi.fn()
  const { client } = renderHookWithClient(() => useRunEnded(7, 'NKE', onEnded))
  await waitFor(() => expect(client.getQueryData(['run', 7])).toEqual(first))
  const invalidated = vi.spyOn(client, 'invalidateQueries')
  const becomes = (next: Run) =>
    act(async () => {
      client.setQueryData(['run', 7], next)
      await notified()
    })
  return { onEnded, invalidated, becomes }
}

describe('useRunEnded', () => {
  it('calls back once when the run ends and reads everything it may have changed again', async () => {
    const { onEnded, invalidated, becomes } = await watching(run({ status: 'queued' }))
    await becomes(run())
    expect(onEnded).not.toHaveBeenCalled()

    await becomes(failed)
    await becomes({ ...failed, error: 'interrupted by a restart' })

    expect(onEnded).toHaveBeenCalledTimes(1)
    expect(onEnded).toHaveBeenCalledWith(failed)
    expect(invalidated.mock.calls.map(([filters]) => filters?.queryKey)).toEqual([
      ['layout', 'NKE'],
      ['panel-data', 'NKE'],
      ['explain', 'NKE'],
      ['company', 'NKE'],
      ['companies'],
      ['research', 'NKE'],
      ['quarter-update', 'NKE'],
      ['runs'],
    ])
  })

  it('refreshes the thread when the assistant finishes', async () => {
    const reply = run({ kind: 'single_agent', request: { agent: 'company-assistant' } })
    const { invalidated, becomes } = await watching(reply)
    await becomes({ ...reply, status: 'completed' })

    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['thread', 'NKE'] })
  })

  it('reads the research again when a run ends', async () => {
    const { invalidated, becomes } = await watching(run())
    await becomes(failed)

    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['research', 'NKE'] })
  })

  it('stays silent about a run that had ended before', async () => {
    const { onEnded, invalidated, becomes } = await watching(failed)
    await becomes({ ...failed, error: 'interrupted by a restart' })

    expect(onEnded).not.toHaveBeenCalled()
    expect(invalidated).not.toHaveBeenCalled()
  })

  it('calls back again when a continued run ends', async () => {
    const { onEnded, becomes } = await watching(run())
    await becomes(failed)
    await becomes(run({ status: 'queued' }))
    await becomes(run({ status: 'completed' }))

    expect(onEnded.mock.calls.map(([ended]) => ended.status)).toEqual(['failed', 'completed'])
  })
})

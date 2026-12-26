import { act, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { notified, renderHookWithClient, serve } from '../../testing.tsx'
import { run } from '../runs/testing.ts'
import { group, message, thread } from './testing.ts'
import { useWorkingReply } from './useWorkingReply.ts'

const RUN_ID = 101
const WORKING = thread([group(message(1, 'Raise the margin.', 'working', null))], {
  working: { question_id: 1, message_id: 1, run_id: RUN_ID },
})
const ANSWERED = thread([group(message(1, 'Raise the margin.'))])

describe('useWorkingReply', () => {
  it('reads the projection again when a reply ends', async () => {
    let ended = false
    serve((_method, url) =>
      url.includes('/runs/') ? run({ id: RUN_ID, status: ended ? 'completed' : 'running' }) : ended ? ANSWERED : WORKING,
    )
    const { client, result } = renderHookWithClient(() => useWorkingReply('NKE'))
    await waitFor(() => expect(client.getQueryData(['run', RUN_ID])).toBeDefined())
    const invalidated = vi.spyOn(client, 'invalidateQueries')
    const read = () => invalidated.mock.calls.map(([filters]) => filters?.queryKey)

    await act(notified)
    expect(read()).not.toContainEqual(['projection', 'NKE'])

    ended = true
    await act(() => client.refetchQueries({ queryKey: ['thread', 'NKE'] }))

    await waitFor(() => expect(result.current).toBeNull())
    await waitFor(() => expect(read()).toContainEqual(['projection', 'NKE']))
    expect(read()).toContainEqual(['projection-tracking', 'NKE'])
    expect(read()).toContainEqual(['verdict', 'NKE'])
  })
})

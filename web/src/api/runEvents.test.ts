import { act } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { fakeStreams, run, runEvent, type FakeEventSource } from '../features/runs/testing.ts'
import { renderHookWithClient, serve } from '../testing.tsx'
import { useContinueRun, useRunEvents, type Run } from './runs.ts'

// The hook writes every 200 ms, and its query hears of the write a timer later.
const WRITTEN_MS = 210

const settle = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms))

let streams: FakeEventSource[]
let stored: Run
let fetched: ReturnType<typeof serve>

const urls = () => streams.map(({ url }) => url)
const runReads = () => fetched.mock.calls.filter(([, init]) => init?.method === 'GET').length

beforeEach(() => {
  vi.useFakeTimers()
  streams = fakeStreams()
  stored = run()
  fetched = serve(() => stored)
})

async function follow(client?: Parameters<typeof renderHookWithClient>[1]) {
  const rendered = renderHookWithClient(() => ({ ...useRunEvents(7), goOn: useContinueRun() }), client)
  await settle()
  return { ...rendered, seqs: () => rendered.result.current.events.map(({ seq }) => seq) }
}

describe('run events', () => {
  it('connects only once the run is read', async () => {
    renderHookWithClient(() => useRunEvents(7))
    expect(streams).toHaveLength(0)

    await settle()
    expect(urls()).toEqual(['/api/runs/7/events/stream?after=0'])
  })

  it('adds each event once in order', async () => {
    const { result, seqs } = await follow()
    expect(result.current).toMatchObject({ events: [], connected: false })
    streams[0].open()
    expect(result.current.connected).toBe(true)

    streams[0].send(runEvent(1), runEvent(2, { kind: 'tool_call' }), runEvent(2))
    await settle(WRITTEN_MS)
    streams[0].send(runEvent(1), runEvent(2), runEvent(3))
    await settle(WRITTEN_MS)

    expect(seqs()).toEqual([1, 2, 3])
    expect(result.current.events[0]).toEqual(runEvent(1))
  })

  it('leaves a lost connection to the browser, which connects again by itself', async () => {
    const { result, seqs } = await follow()
    streams[0].open()
    streams[0].send(runEvent(1))
    streams[0].drop()
    expect(result.current.connected).toBe(false)

    await settle(10_000)
    streams[0].open()
    streams[0].send(runEvent(2))
    await settle(WRITTEN_MS)

    expect(streams).toHaveLength(1)
    expect(seqs()).toEqual([1, 2])
  })

  it('asks for the events after the last one held when it connects again', async () => {
    const { seqs } = await follow()
    streams[0].send(runEvent(1), runEvent(2))
    streams[0].refuse()

    await settle(2999)
    expect(streams).toHaveLength(1)
    await settle(1)
    expect(urls()[1]).toBe('/api/runs/7/events/stream?after=2')

    streams[1].send(runEvent(3))
    await settle(WRITTEN_MS)
    expect(seqs()).toEqual([1, 2, 3])
  })

  it('keeps the events across a remount', async () => {
    const first = await follow()
    streams[0].send(runEvent(1), runEvent(2))
    first.unmount()
    expect(streams[0].readyState).toBe(2)
    await settle(60 * 60 * 1000)

    const second = await follow(first.client)
    expect(second.seqs()).toEqual([1, 2])
    expect(urls()[1]).toBe('/api/runs/7/events/stream?after=2')
  })

  it('closes on the end event', async () => {
    const { result, seqs } = await follow()
    streams[0].open()
    streams[0].send(runEvent(1))
    streams[0].end()
    await settle()

    expect(seqs()).toEqual([1])
    expect(streams[0].readyState).toBe(2)
    expect(result.current.connected).toBe(false)
    await settle(10_000)
    expect(streams).toHaveLength(1)
  })

  it('reads the run again after an event that changes it, and not after a line of the log', async () => {
    await follow()
    expect(runReads()).toBe(1)

    streams[0].send(runEvent(1), runEvent(2, { kind: 'tool_call' }), runEvent(3, { kind: 'tool_result' }))
    await settle(WRITTEN_MS)
    expect(runReads()).toBe(1)

    const kinds = ['run_started', 'step_started', 'usage', 'findings', 'step_finished', 'run_finished', 'run_continued']
    for (const [index, kind] of kinds.entries()) {
      streams[0].send(runEvent(4 + index, { kind }))
      await settle(WRITTEN_MS)
      expect(runReads()).toBe(2 + index)
    }
  })

  it('reads the run a few times only while a long run is replayed', async () => {
    const { seqs } = await follow()
    const replayed = Array.from({ length: 2000 }, (_, index) =>
      runEvent(index + 1, { kind: index % 4 === 0 ? 'usage' : 'text' }),
    )

    streams[0].send(...replayed.slice(0, 1000))
    await settle(WRITTEN_MS)
    streams[0].send(...replayed.slice(1000))
    streams[0].end()
    await settle(WRITTEN_MS)

    expect(seqs()).toHaveLength(2000)
    expect(runReads()).toBe(3)
  })

  it('connects again when an ended run is continued', async () => {
    stored = run({ status: 'failed' })
    const { result, seqs } = await follow()
    streams[0].send(runEvent(1), runEvent(2, { kind: 'run_finished' }))
    streams[0].end()
    await settle()
    expect(streams).toHaveLength(1)

    stored = run({ status: 'queued' })
    await act(() => result.current.goOn.mutateAsync({ runId: 7 }))
    await settle()
    expect(urls().slice(1)).toEqual(['/api/runs/7/events/stream?after=2'])

    streams[1].send(runEvent(3, { kind: 'run_continued' }))
    await settle(WRITTEN_MS)
    expect(seqs()).toEqual([1, 2, 3])
  })
})

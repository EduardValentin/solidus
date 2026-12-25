import { act } from '@testing-library/react'
import { vi } from 'vitest'

import type { Run, RunEvent } from '../../api/runs.ts'

export const run = (changes: Partial<Run> = {}): Run => ({
  id: 7,
  kind: 'close_gaps',
  company: 'NKE',
  request: {},
  status: 'running',
  status_label: 'running',
  error: null,
  result: null,
  conversation: null,
  budget_usd: 3,
  estimated_usd: 0,
  estimate_note: 'Estimated at API list prices; the run draws on the subscription.',
  usage: [],
  steps: [],
  cancel_requested: false,
  created_at: '2026-12-25T12:00:00Z',
  started_at: '2026-12-25T12:00:01Z',
  finished_at: null,
  last_event: 0,
  ...changes,
})

export const runStep = (changes: Partial<Run['steps'][number]> = {}): Run['steps'][number] => ({
  key: 'collect:NKE',
  label: 'Collect NKE',
  agent: 'data-collector',
  status: 'running',
  outcome: null,
  error: null,
  findings: [],
  usage: [],
  estimated_usd: 0,
  attempts: 1,
  started_at: '2026-12-25T12:00:01Z',
  finished_at: null,
  ...changes,
})

export const runEvent = (seq: number, changes: Partial<RunEvent> = {}): RunEvent => ({
  run_id: 7,
  seq,
  at: '2026-12-25T12:00:02Z',
  step: 'collect:NKE',
  kind: 'text',
  payload: { text: `event ${seq}` },
  ...changes,
})

/** The browser's EventSource, which jsdom lacks, with the service's side of the stream in the test's hands. */
export class FakeEventSource extends EventTarget {
  static readonly CONNECTING = 0
  static readonly OPEN = 1
  static readonly CLOSED = 2

  readonly url: string
  readyState: number = FakeEventSource.CONNECTING

  constructor(url: string) {
    super()
    this.url = url
    streams.push(this)
  }

  close() {
    this.readyState = FakeEventSource.CLOSED
  }

  open() {
    this.readyState = FakeEventSource.OPEN
    act(() => void this.dispatchEvent(new Event('open')))
  }

  /** Sends events as the service does, each named by its kind. */
  send(...events: RunEvent[]) {
    act(() => {
      for (const event of events) {
        this.dispatchEvent(new MessageEvent(event.kind, { data: JSON.stringify(event), lastEventId: `${event.seq}` }))
      }
    })
  }

  end() {
    act(() => void this.dispatchEvent(new MessageEvent('end', { data: '{}' })))
  }

  /** The connection is lost and the browser connects again by itself. */
  drop() {
    this.readyState = FakeEventSource.CONNECTING
    act(() => void this.dispatchEvent(new Event('error')))
  }

  /** The browser gives up, as it does when the service answers with an error. */
  refuse() {
    this.readyState = FakeEventSource.CLOSED
    act(() => void this.dispatchEvent(new Event('error')))
  }
}

let streams: FakeEventSource[] = []

/** Puts the fake in the browser's place and returns the connections made, oldest first. */
export function fakeStreams() {
  streams = []
  vi.stubGlobal('EventSource', FakeEventSource)
  return streams
}

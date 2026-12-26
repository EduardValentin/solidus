import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { RunProgress } from './RunProgress.tsx'
import { fakeStreams, run, runEvent, runStep, type FakeEventSource } from './testing.ts'

const collecting = run({ steps: [runStep()] })
const collected = run({ steps: [runStep({ status: 'done' })] })

let streams: FakeEventSource[]
let stored: Run

beforeEach(() => {
  streams = fakeStreams()
  stored = collecting
})

function show() {
  const fetched = serve((method) => {
    if (method === 'POST') stored = { ...stored, cancel_requested: true }
    return stored
  })
  return { fetched, ...renderWithClient(<RunProgress runId={7} />) }
}

const view = () => screen.findByRole('region', { name: 'NKE · Close gaps' })
const stepEnds = async () => {
  await vi.waitFor(() => expect(streams).toHaveLength(1))
  stored = collected
  streams[0].send(runEvent(1, { kind: 'step_finished', payload: {} }))
}

describe('RunProgress', () => {
  it("shows the run's kind, company and status in the service's words", async () => {
    show()

    expect(within(await view()).getByRole('heading', { level: 2 })).toHaveTextContent('NKE · Close gaps')
    expect(await view()).toHaveTextContent('Running')
  })

  it("says the service's sentence for a run it does not know", async () => {
    serve(() => new Response('{"error":"there is no run 7"}', { status: 404 }))
    renderWithClient(<RunProgress runId={7} />)

    expect(await screen.findByRole('alert')).toHaveTextContent('there is no run 7')
  })

  it('reads the run again when a step ends', async () => {
    const { fetched } = show()
    await view()

    await stepEnds()

    expect(await screen.findByText('Done')).toBeInTheDocument()
    expect(fetched).toHaveBeenCalledTimes(2)
  })

  it('gives focus to the ending once the stopped run has no Stop button', async () => {
    show()
    const stop = await screen.findByRole('button', { name: 'Stop run' })
    stop.focus()
    await vi.waitFor(() => expect(streams).toHaveLength(1))

    stored = run({ status: 'cancelled', status_label: 'cancelled' })
    streams[0].end()

    const ending = await screen.findByText('Cancelled: the run was stopped.')
    await vi.waitFor(() => expect(ending.closest('[tabindex="-1"]')).toHaveFocus())
  })

  it('announces a new step state without moving focus', async () => {
    show()
    const stop = await screen.findByRole('button', { name: 'Stop run' })
    const announced = screen.getByRole('status')
    expect(announced).toBeEmptyDOMElement()
    stop.focus()

    await stepEnds()

    await vi.waitFor(() => expect(announced).toHaveTextContent('Collect NKE: done'))
    expect(stop).toHaveFocus()
  })

  it("announces the run's end", async () => {
    show()
    await view()
    await vi.waitFor(() => expect(streams).toHaveLength(1))

    stored = run({ status: 'completed', status_label: 'completed', steps: [runStep({ status: 'done' })] })
    streams[0].end()

    await vi.waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Run completed'))
  })

  it('says why it stopped, when it ran and what it used before the steps', async () => {
    stored = run({
      status: 'budget_reached',
      status_label: 'budget reached',
      finished_at: '2026-12-25T13:00:00Z',
      steps: [runStep({ status: 'done' })],
    })
    show()

    const text = (await view()).textContent!
    const at = (words: string) => text.indexOf(words)
    expect(at('Continue run')).toBeGreaterThanOrEqual(0)
    expect(at('Budget reached: the run stopped')).toBeGreaterThan(at('Continue run'))
    expect(at('Started25 Dec 2026')).toBeGreaterThan(at('Budget reached: the run stopped'))
    expect(at('Ended25 Dec 2026')).toBeGreaterThan(at('Started'))
    expect(at('Collect NKE')).toBeGreaterThan(at('Ended'))
  })

  it('shows its findings and the tokens of each model', async () => {
    const usage = [
      { model: 'alpha-model', input_tokens: 12000, output_tokens: 300, cache_read_tokens: 5000, cache_write_tokens: 2 },
    ]
    stored = run({ usage, steps: [runStep({ status: 'done', findings: ['Capex has two.'] })] })
    show()

    await userEvent.click(await screen.findByRole('button', { name: 'All findings' }))
    expect(screen.getByRole('dialog', { name: 'Findings' })).toHaveTextContent('Capex has two.')
    await userEvent.keyboard('{Escape}')

    await userEvent.click(screen.getByRole('button', { name: 'By model' }))
    const tokens = screen.getByRole('dialog', { name: 'Token usage' })
    expect(tokens).toHaveTextContent(/alpha-model.*Input12,000.*Output300.*Cache read5,000.*Cache write2/)
  })

  it('works by keyboard alone', async () => {
    const { fetched } = show()
    await view()

    await userEvent.tab()
    expect(screen.getByRole('button', { name: 'Stop run' })).toHaveFocus()
    await userEvent.tab()
    expect(screen.getByText('Collect NKE').closest('summary')).toHaveFocus()
    await userEvent.tab({ shift: true })
    await userEvent.keyboard('{Enter}')

    expect(await screen.findByRole('button', { name: 'Stopping' })).toHaveFocus()
    expect(fetched).toHaveBeenCalledWith('/api/runs/7/cancel', expect.objectContaining({ method: 'POST' }))
  })
})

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

  it('works by keyboard alone', async () => {
    const { fetched } = show()
    await view()

    await userEvent.tab()
    const summary = screen.getByText('Events', { exact: false, selector: 'summary' })
    expect(summary).toHaveFocus()
    // A native summary, which a browser toggles on Enter and jsdom does not.
    await userEvent.tab()
    expect(screen.getByRole('button', { name: 'Stop run' })).toHaveFocus()
    await userEvent.keyboard('{Enter}')

    expect(await screen.findByRole('button', { name: 'Stopping' })).toHaveFocus()
    expect(fetched).toHaveBeenCalledWith('/api/runs/7/cancel', expect.objectContaining({ method: 'POST' }))
  })

  // jsdom measures no widths, so this holds only what lets long words and rows wrap; the browser path measures.
  it('fits 390 pixels without sideways scrolling', async () => {
    stored = run({ steps: [runStep({ label: 'Collect', error: 'x'.repeat(200) })] })
    show()

    const shown = await view()
    expect(shown).toHaveClass('min-w-0', 'wrap-anywhere')
    expect(within(shown).getByRole('heading', { level: 2 }).parentElement).toHaveClass('flex-wrap')
    expect(within(shown).getByText('Collect').parentElement).toHaveClass('flex-wrap')
  })
})

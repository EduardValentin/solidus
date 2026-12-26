import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { fakeStreams, run, type FakeEventSource } from '../../features/runs/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { RunsPage } from './RunsPage.tsx'

const WORKING = run({ id: 9 })
const WAITING = run({ id: 8, company: 'DECK', status: 'queued', status_label: 'waiting' })
const DONE = run({ id: 7, company: 'CROX', status: 'completed', status_label: 'done' })

let streams: FakeEventSource[]

beforeEach(() => {
  streams = fakeStreams()
})

function show({ path = '/runs', runs = [WORKING, WAITING, DONE], older = [] as Run[] } = {}) {
  const fetched = serve((_method, url) => {
    if (url.includes('offset=0')) return { runs, more: older.length }
    if (url.includes('offset=')) return { runs: older, more: 0 }
    const id = Number(url.split('/').at(-1))
    const known = [...runs, ...older, run({ id: 2, company: 'LULU' })].find((each) => each.id === id)
    return known ?? Response.json({ error: `there is no run ${id}` }, { status: 404 })
  })
  renderWithClient(
    <MemoryRouter initialEntries={[path]}>
      <RunsPage />
    </MemoryRouter>,
  )
  return fetched
}

const entry = (title: string) => screen.getByText(title).closest('details')!
const titles = () => [...document.querySelectorAll('summary')].map((summary) => summary.textContent)

describe('RunsPage', () => {
  it('opens the working run and closes the others', async () => {
    show()

    expect(await screen.findByRole('heading', { level: 1, name: 'Agent runs' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Usage' })).toHaveAttribute('href', '/usage')
    await screen.findByText('NKE · Close gaps')
    expect(entry('NKE · Close gaps')).toHaveAttribute('open')
    expect(entry('DECK · Close gaps')).not.toHaveAttribute('open')
    expect(entry('CROX · Close gaps')).not.toHaveAttribute('open')
    expect(entry('CROX · Close gaps').querySelector('summary')).toHaveTextContent('Done')
    expect(await within(entry('NKE · Close gaps')).findByRole('button', { name: 'Stop run' })).toBeInTheDocument()
    await waitFor(() => expect(streams).toHaveLength(1))
  })

  it('dates each run in its summary', async () => {
    show()

    await screen.findByText('CROX · Close gaps')
    expect(entry('CROX · Close gaps').querySelector('summary')).toHaveTextContent('25 Dec 2026')
  })

  it("reads a closed run's events once it is opened", async () => {
    show({ runs: [DONE] })
    const summary = await screen.findByText('CROX · Close gaps')
    expect(streams).toHaveLength(0)

    await userEvent.click(summary)

    expect(entry('CROX · Close gaps')).toHaveAttribute('open')
    await waitFor(() => expect(streams).toHaveLength(1))
  })

  it('opens the run its address names', async () => {
    show({ path: '/runs?run=7' })

    await screen.findByText('CROX · Close gaps')
    expect(entry('CROX · Close gaps')).toHaveAttribute('open')
    expect(titles()).toHaveLength(3)
  })

  it("shows a named run that is not on the list's first page above it", async () => {
    show({ path: '/runs?run=2' })

    await screen.findByText('LULU · Close gaps')
    expect(entry('LULU · Close gaps')).toHaveAttribute('open')
    expect(titles()[0]).toContain('LULU')
    expect(titles()).toHaveLength(4)
  })

  it("says the service's sentence for a named run it does not know", async () => {
    show({ path: '/runs?run=99' })

    expect(await screen.findByRole('alert')).toHaveTextContent('there is no run 99')
    expect(titles()).toHaveLength(3)
  })

  it('asks for older runs', async () => {
    const fetched = show({ older: [run({ id: 1, company: 'ON', status: 'failed', status_label: 'failed' })] })

    await userEvent.click(await screen.findByRole('button', { name: 'Show older runs' }))

    expect(await screen.findByText('ON · Close gaps')).toBeInTheDocument()
    expect(entry('ON · Close gaps')).not.toHaveAttribute('open')
    expect(fetched).toHaveBeenCalledWith('/api/runs?limit=20&offset=3', expect.anything())
    expect(screen.queryByRole('button', { name: 'Show older runs' })).toBeNull()
  })

  it('says when no agent has run', async () => {
    show({ runs: [] })

    expect(await screen.findByText('No agent run yet.')).toBeInTheDocument()
  })
})

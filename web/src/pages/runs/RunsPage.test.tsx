import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { fakeStreams, run, type FakeEventSource } from '../../features/runs/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { RunsPage } from './RunsPage.tsx'

const WORKING = run({ id: 9 })
const WAITING = run({ id: 8, company: 'DECK', status: 'queued', status_label: 'waiting' })
const DONE = run({ id: 7, company: 'CROX', status: 'completed', status_label: 'done', estimated_usd: 0.4 })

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

const rows = () => within(screen.getByRole('table', { name: 'Newest first' })).getAllByRole('row').slice(1)

describe('the list of runs', () => {
  it('lists each run with its outcome, date and estimate, and follows none of them', async () => {
    show()

    expect(await screen.findByRole('heading', { level: 1, name: 'Runs' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Usage' })).toHaveAttribute('href', '/usage')
    await screen.findByRole('table', { name: 'Newest first' })
    expect(rows()).toHaveLength(3)
    expect(rows()[2]).toHaveTextContent(/CROX.*Close gaps.*Done.*25 Dec 2026.*\$0\.40/)
    expect(within(rows()[2]).getByRole('link', { name: 'CROX' })).toHaveAttribute('href', '/runs?run=7')
    expect(streams).toHaveLength(0)
  })

  it('opens a run on the whole page and comes back to its row', async () => {
    show()

    await userEvent.click(await screen.findByRole('link', { name: 'CROX' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'CROX · Close gaps' })).toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()

    await userEvent.click(screen.getByRole('link', { name: 'Runs' }))

    await vi.waitFor(() => expect(screen.getByRole('link', { name: 'CROX' })).toBeInTheDocument())
  })

  it('asks for older runs', async () => {
    const fetched = show({ older: [run({ id: 1, company: 'ON', status: 'failed', status_label: 'failed' })] })

    await userEvent.click(await screen.findByRole('button', { name: 'Show older runs' }))

    expect(await screen.findByRole('link', { name: 'ON' })).toBeInTheDocument()
    expect(fetched).toHaveBeenCalledWith('/api/runs?limit=20&offset=3', expect.anything())
    expect(screen.queryByRole('button', { name: 'Show older runs' })).toBeNull()
  })

  it('reads the failed older page again', async () => {
    let failing = true
    const fetched = serve((_method, url) => {
      if (url.includes('offset=0')) return { runs: [DONE], more: 1 }
      if (failing) return Response.json({ error: 'the database is down' }, { status: 503 })
      return { runs: [run({ id: 1, company: 'ON' })], more: 0 }
    })
    renderWithClient(
      <MemoryRouter>
        <RunsPage />
      </MemoryRouter>,
    )

    await userEvent.click(await screen.findByRole('button', { name: 'Show older runs' }))
    await screen.findByRole('alert')
    failing = false
    fetched.mockClear()
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('link', { name: 'ON' })).toBeInTheDocument()
    expect(fetched.mock.calls.map(([url]) => url)).toEqual(['/api/runs?limit=20&offset=1'])
  })

  it('says when no agent has run', async () => {
    show({ runs: [] })

    expect(await screen.findByText('No agent run yet.')).toBeInTheDocument()
  })
})

describe('a run named by the address', () => {
  it('is read on its own, so one outside the first page opens too', async () => {
    const fetched = show({ path: '/runs?run=2' })

    expect(await screen.findByRole('heading', { level: 1, name: 'LULU · Close gaps' })).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Stop run' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Runs' })).toHaveAttribute('href', '/runs')
    await vi.waitFor(() => expect(streams).toHaveLength(1))
    expect(fetched).not.toHaveBeenCalledWith('/api/runs?limit=20&offset=0', expect.anything())
  })

  it("says the service's sentence for one it does not know", async () => {
    show({ path: '/runs?run=99' })

    expect(await screen.findByRole('alert')).toHaveTextContent('there is no run 99')
  })
})

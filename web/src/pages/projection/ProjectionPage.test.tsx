import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { noVerdict, projection, tracked, tracking, verdict } from '../../features/projection/testing.ts'
import { fakeStreams, run } from '../../features/runs/testing.ts'
import { company, renderWithRouter, serve } from '../../testing.tsx'
import { ProjectionPage } from './ProjectionPage.tsx'

const openPage = () => {
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} })
  return renderWithRouter(
    <Routes>
      <Route path="/companies/:ticker/projection" element={<ProjectionPage />} />
    </Routes>,
    { at: '/companies/nke/projection' },
  )
}

const NO_RUNS = { runs: [], more: 0 }
const COMPANY = {
  ...company({ depth: 'researched' }),
  gaps: { groups: [] },
  waiting: [],
  year_end_changes: [],
  proposal_refusal: null,
}
const LAYOUT = { tabs: [], panels: [], hidden: [], defaults: [] }

const answerWith = (changes: Parameters<typeof projection>[0] = {}, stored = noVerdict()) =>
  serve((_, url) => {
    if (url.endsWith('/companies/NKE')) return COMPANY
      if (url.includes('/layout')) return LAYOUT
    if (url.startsWith('/api/runs')) return NO_RUNS
    if (url.endsWith('/verdict')) return stored
    return url.endsWith('/tracking') ? tracking([tracked('growth')]) : projection(changes)
  })

describe('ProjectionPage', () => {
  it('a company without a projection shows No projection yet', async () => {
    const fetched = serve((_, url) => {
      if (url.endsWith('/companies/NKE')) return COMPANY
      if (url.includes('/layout')) return LAYOUT
      return url.startsWith('/api/runs') ? NO_RUNS : Response.json({ error: 'NKE has no projection' }, { status: 404 })
    })
    openPage()

    expect(await screen.findByText('No projection yet.')).toBeVisible()
    expect(screen.getByRole('heading', { level: 1, name: 'NKE' })).toHaveFocus()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Propose a projection' })).toBeVisible()
    expect(screen.queryByRole('link', { name: 'Settle it by asking' })).toBeNull()
    expect(fetched).not.toHaveBeenCalledWith(expect.stringContaining('/tracking'), expect.anything())
  })

  it('a settled projection is not offered for settling', async () => {
    answerWith({ state: 'settled', settled_at: '2026-12-20T12:00:00+00:00' })
    openPage()

    expect(await screen.findByRole('button', { name: 'Propose again' })).toBeVisible()
    expect(screen.queryByRole('link', { name: 'Settle it by asking' })).toBeNull()
  })

  it('a projection changed since it was settled is settled by asking again', async () => {
    answerWith({ state: 'changed_since_settled', settled_at: '2026-12-20T12:00:00+00:00' })
    openPage()

    expect(await screen.findByRole('link', { name: 'Settle it by asking' })).toBeVisible()
  })

  it('a projection is settled by asking and can be proposed again', async () => {
    answerWith({ lens: 'value', rationale: 'Cash is returned.' })
    openPage()

    expect(await screen.findByRole('link', { name: 'Settle it by asking' })).toHaveAttribute(
      'href',
      '/companies/NKE/questions?scope=projection',
    )
    expect(screen.getByText('Lens: value')).toBeVisible()
    expect(await screen.findByRole('button', { name: 'Propose again' })).toBeVisible()
  })

  it('shows the new projection when the run ends', async () => {
    const streams = fakeStreams()
    let ended = false
    const proposing = () =>
      run({ kind: 'propose_projection', status: ended ? 'completed' : 'running' })
    serve((_, url) => {
      if (url.endsWith('/companies/NKE')) return COMPANY
      if (url.includes('/layout')) return LAYOUT
      if (url.includes('active=true')) return { runs: ended ? [] : [proposing()], more: 0 }
      if (url.startsWith('/api/runs')) return proposing()
      if (url.endsWith('/tracking')) return tracking([])
      if (url.endsWith('/verdict')) return noVerdict()
      return ended ? projection() : Response.json({ error: 'NKE has no projection' }, { status: 404 })
    })
    openPage()
    expect(await screen.findByText('No projection yet.')).toBeVisible()
    await vi.waitFor(() => expect(streams).toHaveLength(1))

    ended = true
    streams[0].end()

    expect(await screen.findByRole('region', { name: 'Base case projection' })).toBeVisible()
    expect(screen.getByRole('heading', { level: 2, name: /NKE/ })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Propose again' })).toBeVisible()
  })

  it('the summary compares the three cases', async () => {
    answerWith()
    openPage()

    const summary = await screen.findByRole('table', { name: 'The three cases' })
    for (const name of ['Bull', 'Base', 'Bear']) {
      expect(within(summary).getByRole('columnheader', { name })).toBeVisible()
    }
    expect(screen.getByRole('radio', { name: 'Base' })).toBeChecked()
    expect(screen.getByRole('region', { name: 'Base case projection' })).toBeVisible()
    expect(await screen.findByRole('region', { name: 'Tracked assumptions' })).toBeVisible()
    expect(screen.getByText('Proposed')).toBeVisible()
    expect(screen.getByRole('link', { name: 'All projections' })).toHaveAttribute('href', '/projections')
  })

  it('puts the projection and tracking before the verdict and reasoning', async () => {
    answerWith({ state: 'settled', settled_at: '2026-12-20T12:00:00+00:00', rationale: 'Cash is returned.' }, verdict())
    openPage()

    expect(await screen.findByText('Investable')).toBeVisible()
    expect(await screen.findByRole('button', { name: 'Get the verdict' })).not.toHaveAttribute('aria-disabled')
    const order = screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)
    expect(order.slice(-5)).toEqual(['Annual return', 'Projection', 'Tracking', 'Verdict', 'Reasoning'])
  })

  it('says why the verdict could not be read, and shows the rest', async () => {
    serve((_, url) => {
      if (url.endsWith('/companies/NKE')) return COMPANY
      if (url.includes('/layout')) return LAYOUT
      if (url.startsWith('/api/runs')) return NO_RUNS
      if (url.endsWith('/verdict')) return Response.json({ error: 'the verdict is locked' }, { status: 503 })
      return url.endsWith('/tracking') ? tracking([]) : projection()
    })
    openPage()

    expect(await screen.findByRole('alert')).toHaveTextContent('The verdict could not be read: the verdict is locked')
    expect(screen.getByRole('region', { name: 'Base case projection' })).toBeVisible()
  })

  it('shows and tracks the chosen case', async () => {
    answerWith()
    openPage()

    await userEvent.click(await screen.findByRole('radio', { name: 'Bear' }))

    expect(screen.getByRole('region', { name: 'Bear case projection' })).toBeVisible()
    expect(screen.queryByRole('region', { name: 'Tracked assumptions' })).not.toBeInTheDocument()
  })

  it('warnings are listed', async () => {
    answerWith({ warnings: ['The price is a week old.', 'Revenue has no reported figure.'] })
    openPage()

    await screen.findByText('The price is a week old.')
    const items = screen.getAllByRole('listitem')
    expect(items.map((item) => item.textContent)).toEqual(
      expect.arrayContaining(['The price is a week old.', 'Revenue has no reported figure.']),
    )
  })

  it('says why the projection could not be read and tries again', async () => {
    let failing = true
    serve((_, url) => {
      if (url.endsWith('/companies/NKE')) return COMPANY
      if (url.includes('/layout')) return LAYOUT
      if (url.startsWith('/api/runs')) return NO_RUNS
      if (failing) return new Response('{"error":"the database is down"}', { status: 503 })
      if (url.endsWith('/verdict')) return noVerdict()
      return url.endsWith('/tracking') ? tracking([]) : projection()
    })
    openPage()

    expect(await screen.findByRole('alert', {}, { timeout: 15000 })).toHaveTextContent('the database is down')
    failing = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('region', { name: 'Base case projection' })).toBeVisible()
  }, 20000)
})

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { describe, expect, it } from 'vitest'

import { projection, tracked, tracking } from '../../features/projection/testing.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { ProjectionPage } from './ProjectionPage.tsx'

const openPage = () =>
  renderWithRouter(
    <Routes>
      <Route path="/companies/:ticker/projection" element={<ProjectionPage />} />
    </Routes>,
    { at: '/companies/nke/projection' },
  )

const answerWith = (changes: Parameters<typeof projection>[0] = {}) =>
  serve((_, url) => (url.endsWith('/tracking') ? tracking([tracked('growth')]) : projection(changes)))

describe('ProjectionPage', () => {
  it('a company without a projection shows No projection yet', async () => {
    const fetched = serve(() => Response.json({ error: 'NKE has no projection' }, { status: 404 }))
    openPage()

    expect(await screen.findByText('No projection yet.')).toBeVisible()
    expect(screen.getByRole('heading', { level: 1, name: 'NKE projection' })).toHaveFocus()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(fetched).toHaveBeenCalledTimes(1)
  })

  it('the summary compares the three cases', async () => {
    answerWith()
    openPage()

    const summary = (await screen.findByRole('heading', { name: 'Annual return' })).parentElement!
    for (const name of ['Bull', 'Base', 'Bear']) expect(within(summary).getByText(name)).toBeVisible()
    expect(screen.getByRole('radio', { name: 'Base' })).toBeChecked()
    expect(screen.getByRole('region', { name: 'Base case projection' })).toBeVisible()
    expect(await screen.findByRole('region', { name: 'Tracking' })).toBeVisible()
    expect(screen.getByText('Proposed')).toBeVisible()
    expect(screen.getByRole('link', { name: 'All projections' })).toHaveAttribute('href', '/projections')
  })

  it('shows and tracks the chosen case', async () => {
    answerWith()
    openPage()

    await userEvent.click(await screen.findByRole('radio', { name: 'Bear' }))

    expect(screen.getByRole('region', { name: 'Bear case projection' })).toBeVisible()
    expect(screen.queryByRole('region', { name: 'Tracking' })).not.toBeInTheDocument()
  })

  it('warnings are listed', async () => {
    answerWith({ warnings: ['The price is a week old.', 'Revenue has no reported figure.'] })
    openPage()

    const items = await screen.findAllByRole('listitem')
    expect(items.map((item) => item.textContent)).toEqual(
      expect.arrayContaining(['The price is a week old.', 'Revenue has no reported figure.']),
    )
  })

  it('says why the projection could not be read and tries again', async () => {
    let failing = true
    serve((_, url) => {
      if (failing) return new Response('{"error":"the database is down"}', { status: 503 })
      return url.endsWith('/tracking') ? tracking([]) : projection()
    })
    openPage()

    expect(await screen.findByRole('alert', {}, { timeout: 15000 })).toHaveTextContent('the database is down')
    failing = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('region', { name: 'Base case projection' })).toBeVisible()
  }, 20000)
})

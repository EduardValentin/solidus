import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { HomePage } from './HomePage.tsx'
import { MemoryRouter } from 'react-router'
import { projectionList } from '../../features/projection/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'

const renderPage = () =>
  renderWithClient(
    <MemoryRouter>
      <HomePage />
    </MemoryRouter>,
  )

const serveCompanies = (companies: () => unknown, projections: () => unknown = () => projectionList([])) =>
  serve((_, url) => (url.includes('/projections') ? projections() : companies()))

describe('HomePage', () => {
  it('says the list is loading, then lists the companies', async () => {
    serveCompanies(() => [company()])
    renderPage()

    expect(screen.getByRole('status')).toHaveTextContent('Loading companies')
    expect(await screen.findByRole('rowheader', { name: /NKE/ })).toBeVisible()
  })

  it('says why the list failed and tries again', async () => {
    let failing = true
    serveCompanies(() => (failing ? new Response('{"error":"the database is down"}', { status: 503 }) : [company()]))
    renderPage()

    expect(await screen.findByRole('alert')).toHaveTextContent('the database is down')
    failing = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('table')).toBeVisible()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('says how to start when there is no company yet', async () => {
    serveCompanies(() => [])
    renderPage()

    expect(await screen.findByText(/No company yet/)).toBeVisible()
    expect(screen.getByRole('button', { name: 'Search companies' })).toBeVisible()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('searchbox', { name: 'Name or ticker' })).not.toBeInTheDocument()
  })

  it("adds each company's base case return to its row", async () => {
    const fetched = serveCompanies(
      () => [company()],
      () => projectionList(),
    )
    renderPage()

    expect(await screen.findByRole('link', { name: /\+8\.4% a year\s*base case of NKE/ })).toHaveAttribute(
      'href',
      '/companies/NKE/projection',
    )
    expect(fetched).toHaveBeenCalledWith('/api/projections?limit=200&offset=0', expect.anything())
  })

  it('lists the companies when the projections cannot be read', async () => {
    serveCompanies(
      () => [company()],
      () => new Response('{"error":"the database is down"}', { status: 503 }),
    )
    renderPage()

    expect(await screen.findByRole('rowheader', { name: /NKE/ })).toBeVisible()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

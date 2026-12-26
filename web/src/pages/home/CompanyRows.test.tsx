import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { CompanyEntry, Job } from '../../api/companies.ts'
import { listed } from '../../features/projection/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { CompanyTable } from './CompanyTable.tsx'

function renderRow(changes: Partial<CompanyEntry>, projection?: ReturnType<typeof listed>, load = vi.fn()) {
  return renderWithClient(
    <MemoryRouter>
      <CompanyTable companies={[company(changes)]} projections={projection && [projection]} loads={{ loads: {}, load }} />
    </MemoryRouter>,
  )
}

const row = () => screen.getByRole('rowheader').closest('tr')!

describe('a company row', () => {
  it("links the company's name to its page", () => {
    renderRow({})

    expect(screen.getByRole('link', { name: /NKE\s*NIKE, Inc\./ })).toHaveAttribute('href', '/companies/NKE')
  })

  it('counts what needs attention and shows each sentence on request', async () => {
    renderRow({ attention: ['2 line items have no source', 'data is more than seven days old'] })

    await userEvent.click(screen.getByRole('button', { name: '2 notes for NKE' }))

    const notes = within(screen.getByRole('dialog', { name: 'NKE notes' })).getAllByRole('listitem')
    expect(notes.map((note) => note.textContent)).toEqual([
      '2 line items have no source',
      'data is more than seven days old',
    ])
  })

  it('shows a waiting job with its progress', () => {
    renderRow({ jobs: [{ id: 1, status: 'running', progress: 'Collecting documents' } as Job] })

    expect(row()).toHaveTextContent('Running')
    expect(row()).toHaveTextContent('Collecting documents')
    expect(row()).not.toHaveTextContent('Up to date')
  })

  it('keeps the warning beside a job that waits', async () => {
    renderRow({ warning: 'the figures need a look', jobs: [{ id: 1, status: 'queued' } as Job] })

    expect(row()).toHaveTextContent('Waiting')
    await userEvent.click(screen.getByRole('button', { name: 'Warning for NKE' }))

    expect(screen.getByRole('dialog')).toHaveTextContent('the figures need a look')
  })

  it('keeps the notes beside a job that runs', () => {
    renderRow({ attention: ['2 line items have no source'], jobs: [{ id: 1, status: 'running' } as Job] })

    expect(row()).toHaveTextContent('Running')
    expect(screen.getByRole('button', { name: '1 note for NKE' })).toBeVisible()
  })

  it('shows a loading company with no figures', () => {
    const { container } = renderRow({ depth: null, loaded_at: null, jobs: [{ id: 1, status: 'running' } as Job] })

    expect(row()).toHaveTextContent('Loading')
    expect(row()).not.toHaveTextContent('$')
    expect(container.querySelector('rect')).toBeNull()
  })

  it('offers to load again a company that did not load', async () => {
    const load = vi.fn()
    renderRow({ depth: null, loaded_at: null, attention: ['not loaded; ask for the load again'] }, undefined, load)

    expect(row()).toHaveTextContent('not loaded; ask for the load again')
    await userEvent.click(screen.getByRole('button', { name: 'Retry loading NIKE, Inc.' }))

    expect(load).toHaveBeenCalledWith({ ticker: 'NKE', name: 'NIKE, Inc.', loaded: false })
  })

  it('shows the depth with the date of the data', () => {
    renderRow({ depth: 'researched', refreshed_at: '2026-12-23T12:00:00Z' })

    expect(row()).toHaveTextContent('Researched23 Dec 2026')
    expect(row()).toHaveTextContent('Up to date')
  })

  it('shows a warning', async () => {
    renderRow({ warning: "a bank's statements do not fit the standard rows" })

    await userEvent.click(screen.getByRole('button', { name: 'Warning for NKE' }))

    expect(screen.getByRole('dialog')).toHaveTextContent("a bank's statements do not fit the standard rows")
  })

  it('links the base case on a line of its own, for a list with no column for it', () => {
    renderRow({}, listed())

    expect(screen.getByRole('link', { name: 'Base +8.4% a year for NKE' })).toHaveAttribute(
      'href',
      '/companies/NKE/projection',
    )
  })

  it('opens the return and every tracking count from a row that is up to date', async () => {
    renderRow({}, listed())

    await userEvent.click(screen.getAllByRole('button', { name: 'Tracking for NKE' })[0])

    const dialog = screen.getByRole('dialog', { name: 'NKE notes' })
    expect(dialog).toHaveTextContent('Base case+8.4% a year')
    expect(dialog).toHaveTextContent(/Base case tracking\d+ ahead, \d+ on track, \d+ behind, \d+ no data/)
  })

  it('offers no tracking action where a warning already opens the notes', async () => {
    renderRow({ warning: 'the figures need a look' }, listed())

    expect(screen.queryByRole('button', { name: 'Tracking for NKE' })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Warning for NKE' }))

    expect(screen.getByRole('dialog')).toHaveTextContent('Base case+8.4% a year')
  })

  it('says a projection whose base case has no values has none, and links it', () => {
    renderRow({}, listed({ cases: [] }))

    expect(screen.getByRole('link', { name: 'Base · Not valued for NKE' })).toBeVisible()
  })

  it('shows revenue with its change and bars', () => {
    const years = [2024, 2025, 2026].map((fiscal_year) => ({ fiscal_year, value: fiscal_year === 2025 ? null : 46.4e9 }))
    const { container } = renderRow({ revenue: { years, growth_pct: 0.2, compared_with: 2025, last_known: null } })

    expect(row()).toHaveTextContent('$46.4B')
    expect(row()).toHaveTextContent('+0.2% from FY2025')
    expect(container.querySelectorAll('rect')).toHaveLength(2)
  })

  it('dates the last known figure when the latest year has none', () => {
    const years = [{ fiscal_year: 2024, value: 46.4e9 }, { fiscal_year: 2025, value: null }]
    renderRow({ revenue: { years, growth_pct: null, compared_with: null, last_known: years[0] } })

    expect(row()).toHaveTextContent('$46.4BNo FY2025 figure. Last known FY2024')
    expect(row()).not.toHaveTextContent('%')
  })

  it('shows a dash without revenue', () => {
    const { container } = renderRow({})

    expect(screen.getByRole('cell', { name: 'No revenue' })).toBeVisible()
    expect(container.querySelector('rect')).toBeNull()
  })

  it('marks and unmarks a favourite, and says why when that fails', async () => {
    const fetched = serve(() => new Response('{"error":"the service is busy; try again"}', { status: 503 }))
    renderRow({ favourite: true })
    const toggle = screen.getByRole('button', { name: 'Favourite NKE' })
    expect(toggle).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(toggle)

    expect(fetched).toHaveBeenCalledWith(
      '/api/companies/NKE/favourite',
      expect.objectContaining({ method: 'PUT', body: '{"favourite":false}' }),
    )
    expect(await screen.findByRole('alert')).toHaveTextContent('the service is busy; try again')
  })
})

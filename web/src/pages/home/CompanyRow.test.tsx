import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { CompanyEntry, Job } from '../../api/companies.ts'
import { listed } from '../../features/projection/testing.ts'
import { CompanyRow } from './CompanyRow.tsx'
import { company, renderWithClient, serve } from '../../testing.tsx'

function renderRow(changes: Partial<CompanyEntry>, projection?: ReturnType<typeof listed>) {
  return renderWithClient(
    <MemoryRouter>
      <table>
        <tbody>
          <CompanyRow company={company(changes)} projection={projection} />
        </tbody>
      </table>
    </MemoryRouter>,
  )
}

const row = () => screen.getByRole('row')

describe('CompanyRow', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-12-25T12:00:00Z'))
  })

  it("links the company's name to its page", () => {
    renderRow({})

    expect(screen.getByRole('link', { name: /NKE\s*NIKE, Inc\./ })).toHaveAttribute('href', '/companies/NKE')
  })

  it('shows gaps', () => {
    renderRow({ attention: ['2 line items have no source', 'data is more than seven days old'] })

    expect(screen.getByRole('rowheader', { name: /NKE\s*NIKE, Inc\./ })).toBeVisible()
    expect(row()).toHaveTextContent('Needs attention')
    expect(row()).toHaveTextContent('2 line items have no source')
    expect(row()).toHaveTextContent('data is more than seven days old')
    expect(row()).not.toHaveTextContent('Up to date')
  })

  it('shows a waiting job with its progress', () => {
    renderRow({ jobs: [{ status: 'running', progress: 'Collecting documents' } as Job] })

    expect(row()).toHaveTextContent('Running')
    expect(row()).toHaveTextContent('Collecting documents')
    expect(row()).not.toHaveTextContent('Up to date')
  })

  it('shows the age of the data', () => {
    renderRow({ depth: 'researched', refreshed_at: '2026-12-23T12:00:00Z' })

    expect(row()).toHaveTextContent('Researched · 2d ago')
    expect(row()).toHaveTextContent('Up to date')
  })

  it('shows the base return and counts', () => {
    renderRow({}, listed())

    expect(row()).toHaveTextContent('Base case +8.4% a year')
    expect(row()).toHaveTextContent('1 ahead, 2 on track, 3 behind, 4 no data')
  })

  it('says a projection whose base case has no values has none', () => {
    renderRow({}, listed({ cases: [] }))

    expect(row()).toHaveTextContent('Base case not valued')
  })

  it('shows nothing for a company without a projection', () => {
    renderRow({})

    expect(row()).not.toHaveTextContent(/Base case|ahead/)
  })

  it('shows a warning', () => {
    renderRow({ warning: "a bank's statements do not fit the standard rows" })

    expect(row()).toHaveTextContent("a bank's statements do not fit the standard rows")
  })

  it('shows no depth for a company not loaded', () => {
    renderRow({ depth: null, loaded_at: null, attention: ['not loaded; ask for the load again'] })

    expect(row()).not.toHaveTextContent(/Loaded|ago/)
    expect(row()).not.toHaveTextContent('Up to date')
  })

  it('shows revenue with its change and bars', () => {
    const years = [2024, 2025, 2026].map((fiscal_year) => ({ fiscal_year, value: fiscal_year === 2025 ? null : 46.4e9 }))
    const { container } = renderRow({ revenue: { years, growth_pct: 0.2, compared_with: 2025, last_known: null } })

    expect(row()).toHaveTextContent('$46.4B')
    expect(row()).toHaveTextContent('Up 0.2% vs FY2025')
    expect(container.querySelectorAll('rect')).toHaveLength(2)
  })

  it('labels the figure as revenue of its latest year, leaving the word to the column heading when read aloud', () => {
    renderRow({ revenue: { years: [{ fiscal_year: 2025, value: 46.4e9 }], growth_pct: null, compared_with: null, last_known: null } })

    const label = screen.getByText('Revenue')
    expect(label).toHaveAttribute('aria-hidden', 'true')
    expect(label.parentElement).toHaveTextContent('Revenue FY2025')
  })

  it('says there is no figure for the latest year, and the last one known', () => {
    const years = [{ fiscal_year: 2024, value: 46.4e9 }, { fiscal_year: 2025, value: null }]
    renderRow({ revenue: { years, growth_pct: null, compared_with: null, last_known: years[0] } })

    expect(row()).toHaveTextContent('No FY2025 figure. Last known: $46.4B in FY2024.')
    expect(row()).not.toHaveTextContent(/(Up|Down) [0-9$]/)
  })

  it('shows a dash without revenue', () => {
    const { container } = renderRow({})

    expect(screen.getByRole('cell', { name: '— No revenue' })).toBeVisible()
    expect(container.querySelector('rect')).toBeNull()
  })

  it('shows the renewal sentence the service gives', () => {
    renderRow({ depth: 'researched', attention: ['2 research items need renewal'] })

    expect(row()).toHaveTextContent('Needs attention')
    expect(row()).toHaveTextContent('2 research items need renewal')
  })

  it('links to no questions, which the company page does', () => {
    renderRow({})

    expect(screen.queryByRole('link', { name: /Questions/ })).not.toBeInTheDocument()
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

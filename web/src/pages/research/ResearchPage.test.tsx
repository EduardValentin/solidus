import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { ResearchItem } from '../../api/research.ts'
import { judgment, kinds, section } from '../../features/research/testing.ts'
import { panel } from '../../panels/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { ResearchPage } from './ResearchPage.tsx'

const call = (quarter: string) => section(`calls/${quarter}`, { title: `Earnings call ${quarter}` })

const ITEMS = [
  section('verdict', { title: 'Verdict', state: 'missing', text: null, rests_on: null }),
  section('competitive_position', { title: 'What protects the business (moat)' }),
  call('FY2025Q4'),
  call('FY2026Q1'),
  judgment('statement:balance_sheet', { text: 'Cash covers the debt.' }),
]

function open({ items = ITEMS as ResearchItem[], companies = [company({ depth: 'researched' })], hash = '' } = {}) {
  const fetched = serve((_method, url) => {
    if (url === '/api/companies') return companies
    if (url.includes('/research?')) return { latest: {}, items, more: 0 }
    if (url.includes('/run-kinds')) return kinds
    return { runs: [], more: 0 }
  })
  showPage(hash)
  return fetched
}

function showPage(hash = '') {
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} })
  renderWithClient(
    <MemoryRouter initialEntries={[`/companies/nke/research${hash}`]}>
      <Routes>
        <Route path="/companies/:ticker/research" element={<ResearchPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

const headings = () => screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)

describe('ResearchPage', () => {
  it("shows the reports in the service's order and the calls newest first", async () => {
    open()

    expect(await screen.findByRole('heading', { level: 1, name: 'NIKE, Inc. research' })).toBeVisible()
    await screen.findByRole('heading', { level: 2, name: 'Verdict' })
    expect(headings()).toEqual([
      'Verdict',
      'What protects the business (moat)',
      'Earnings call FY2026Q1',
      'Earnings call FY2025Q4',
      'Financial judgments',
    ])
    expect(screen.getByRole('link', { name: 'Judgments' })).toHaveAttribute('href', '/companies/nke/research#judgments')
    expect(screen.getByRole('link', { name: 'Questions' })).toHaveAttribute('href', '/companies/NKE/questions')
    expect(await screen.findByRole('button', { name: 'Research again' })).toBeVisible()
    expect(screen.getAllByRole('button', { name: 'Judge again' }).length).toBeGreaterThan(0)
  })

  it('lists every report in the contents', async () => {
    open()

    const contents = await screen.findByRole('navigation', { name: 'Report contents', hidden: true })
    const links = within(contents).getAllByRole('link', { hidden: true })
    expect(links.map((link) => [link.textContent, link.getAttribute('href')])).toEqual([
      ['Verdict', '/companies/nke/research#section-verdict'],
      ['What protects the business (moat)', '/companies/nke/research#section-competitive_position'],
      ['FY2026 Q1', '/companies/nke/research#section-calls-FY2026Q1'],
      ['FY2025 Q4', '/companies/nke/research#section-calls-FY2025Q4'],
    ])
  })

  it('opens the judgment its address names', async () => {
    open({ hash: '#judgment-statement-balance_sheet' })

    const reason = await screen.findByText('Cash covers the debt.')
    await waitFor(() => expect(reason.closest('details')).toHaveAttribute('open'))
    expect(reason.closest('details')!.querySelector('summary')).toHaveFocus()
  })

  it('takes the reader back to the contents', async () => {
    open()
    const user = userEvent.setup()

    await user.click((await screen.findAllByRole('link', { name: 'Contents ↑' }))[0]!)

    const contents = screen.getByText('Contents').closest('details')!
    await waitFor(() => expect(contents).toHaveAttribute('open'))
    expect(screen.getByText('Contents').closest('summary')).toHaveFocus()
  })

  it('names a judgment of a panel by the panel', async () => {
    const judged = judgment('panel:7', { title: '7', shown_with: null })
    serve((_method, url) => {
      if (url === '/api/companies') return [company({ depth: 'researched' })]
      if (url.includes('/research?')) return { latest: {}, items: [judged], more: 0 }
      if (url.includes('/layout')) return { panels: [panel({ id: 7, title: 'Revenue and margins' })], hidden: [] }
      return { runs: [], more: 0 }
    })
    showPage()

    expect(await screen.findByText('Revenue and margins')).toBeVisible()
  })

  it('offers research for a company that is only loaded', async () => {
    const items = [section('business', { state: 'missing', text: null }), judgment('statement:balance_sheet', { state: 'missing', level: null })]
    open({ items, companies: [company()] })

    expect(await screen.findByRole('button', { name: 'Research this company' })).toBeVisible()
    expect(screen.queryByRole('heading', { level: 2 })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Judge again' })).not.toBeInTheDocument()
  })

  it('says a company that is not loaded has nothing to read', async () => {
    const fetched = open({ companies: [] })

    expect(await screen.findByText(/NKE is not loaded/)).toBeVisible()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(fetched).not.toHaveBeenCalledWith(expect.stringContaining('/research'), expect.anything())
  })
})

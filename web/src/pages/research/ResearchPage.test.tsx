import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { CompanyStatus } from '../../api/companies.ts'
import type { ResearchItem } from '../../api/research.ts'
import { judgment, kinds, section } from '../../features/research/testing.ts'
import { panel } from '../../panels/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { ResearchPage } from './ResearchPage.tsx'
import { Button } from '../../ui/Button.tsx'

const call = (quarter: string) => section(`calls/${quarter}`, { title: `Earnings call ${quarter}` })

const ITEMS = [
  section('verdict', { title: 'Verdict', state: 'missing', text: null, rests_on: null }),
  section('competitive_position', { title: 'What protects the business (moat)' }),
  call('FY2025Q4'),
  call('FY2026Q1'),
  judgment('statement:balance_sheet', { text: 'Cash covers the debt.' }),
]

type Served = { items?: ResearchItem[]; status?: Partial<CompanyStatus>; layout?: object }

function answer({ items = ITEMS, status = { depth: 'researched' }, layout = {} }: Served) {
  return serve((_method, url) => {
    if (url === '/api/companies/NKE') {
      return { ...company(status), gaps: { groups: [] }, waiting: [], year_end_changes: [] }
    }
    if (url.includes('/research?')) return { latest: {}, items, more: 0 }
    if (url.includes('/layout')) return { tabs: [], panels: [], hidden: [], defaults: [], ...layout }
    if (url.includes('/run-kinds')) return kinds
    return { runs: [], more: 0 }
  })
}

function open({ hash = '', wide = false, ...served }: Served & { hash?: string; wide?: boolean } = {}) {
  const fetched = answer(served)
  vi.stubGlobal('matchMedia', () => Object.assign(new EventTarget(), { matches: wide }))
  showPage(hash)
  return fetched
}

function Back() {
  const navigate = useNavigate()
  return <Button onClick={() => navigate(-1)}>Back</Button>
}

function showPage(hash = '') {
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} })
  renderWithClient(
    <MemoryRouter initialEntries={[`/companies/nke/research${hash}`]}>
      <Routes>
        <Route path="/companies/:ticker/research" element={<ResearchPage />} />
      </Routes>
      <Back />
    </MemoryRouter>,
  )
}

const report = () => screen.getByRole('article')
const reportTitle = () => within(report()).getByRole('heading', { level: 2 }).textContent

async function openContents() {
  await userEvent.click(await screen.findByRole('button', { name: 'Contents' }))
  return within(screen.getByRole('navigation', { name: 'Report contents' }))
}

describe('ResearchPage', () => {
  it('opens on the first report that can be read, with the views and the request', async () => {
    open()

    expect(await screen.findByRole('heading', { level: 1, name: 'NKE' })).toBeVisible()
    await screen.findByRole('article')
    expect(reportTitle()).toBe('What protects the business (moat)')
    expect(screen.getByRole('link', { name: 'Reports' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Judgments' })).toHaveAttribute('href', '/companies/nke/research#judgments')
    expect(screen.getByRole('link', { name: 'Earnings call FY2026Q1' })).toHaveAttribute(
      'href',
      '/companies/nke/research#section-calls-FY2026Q1',
    )
    expect(await screen.findByRole('button', { name: 'Research again' })).toBeVisible()
  })

  it("lists every report in the service's order and the calls newest first", async () => {
    open()

    const contents = await openContents()
    expect(contents.getAllByRole('link').map((link) => [link.textContent, link.getAttribute('href')])).toEqual([
      ['Verdict Not written', '/companies/nke/research#section-verdict'],
      ['What protects the business (moat)', '/companies/nke/research#section-competitive_position'],
      ['Earnings call FY2026Q1', '/companies/nke/research#section-calls-FY2026Q1'],
      ['Earnings call FY2025Q4', '/companies/nke/research#section-calls-FY2025Q4'],
    ])
  })

  it('keeps the contents beside the report where there is room', async () => {
    open({ wide: true })

    expect(await screen.findByRole('navigation', { name: 'Report contents' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Contents' })).not.toBeInTheDocument()
  })

  it('opens the report chosen from the contents and gives it the focus', async () => {
    open()

    const contents = await openContents()
    await userEvent.click(contents.getByRole('link', { name: 'Earnings call FY2025Q4' }))

    await waitFor(() => expect(reportTitle()).toBe('Earnings call FY2025Q4'))
    expect(screen.queryByRole('dialog')).toBeNull()
    await waitFor(() => expect(document.getElementById('section-calls-FY2025Q4')).toHaveFocus())
  })

  it('says beside a report’s title what keeps it from being read as current, in the column and the sheet', async () => {
    const items = [
      ...ITEMS,
      section('strategy', { title: 'Strategy', state: 'has_findings', text: null }),
      section('risks', { title: 'Risks', needs_renewal: true }),
    ]
    open({ items })
    const contents = await openContents()

    expect(contents.getByRole('link', { name: 'Verdict Not written' })).toBeVisible()
    expect(contents.getByRole('link', { name: 'Strategy Withheld' })).toBeVisible()
    expect(contents.getByRole('link', { name: 'Risks Needs renewal' })).toBeVisible()
    expect(contents.getByRole('link', { name: 'What protects the business (moat)' })).toBeVisible()
  })

  it('says it in the contents kept beside the report too', async () => {
    open({ wide: true })

    expect(await screen.findByRole('link', { name: 'Verdict Not written' })).toBeVisible()
  })

  it('gives the focus to the report that Back shows again', async () => {
    open()
    const contents = await openContents()
    await userEvent.click(contents.getByRole('link', { name: 'Earnings call FY2025Q4' }))
    await waitFor(() => expect(reportTitle()).toBe('Earnings call FY2025Q4'))

    await userEvent.click(screen.getByRole('button', { name: 'Back' }))

    await waitFor(() => expect(reportTitle()).toBe('What protects the business (moat)'))
    await waitFor(() => expect(report()).toContainElement(document.activeElement as HTMLElement))
  })

  it('shows the judgments, and judges again from there', async () => {
    open({ hash: '#judgments' })

    expect(await screen.findByRole('list', { name: 'Financial judgments' })).toBeVisible()
    expect(screen.queryByRole('article')).toBeNull()
    expect(screen.getAllByRole('button', { name: 'Judge again' }).length).toBeGreaterThan(0)
  })

  it('opens the judgment its address names', async () => {
    open({ hash: '#judgment-statement-balance_sheet' })

    const reason = await screen.findByText('Cash covers the debt.')
    await waitFor(() => expect(reason.closest('details')).toHaveAttribute('open'))
    expect(reason.closest('details')!.querySelector('summary')).toHaveFocus()
  })

  it('names a judgment of a panel by the panel', async () => {
    const judged = judgment('panel:7', { title: '7', shown_with: null })
    open({ items: [judged], layout: { panels: [panel({ id: 7, title: 'Revenue and margins' })] }, hash: '#judgments' })

    expect(await screen.findByText('Revenue and margins')).toBeVisible()
  })

  it('offers research for a company that is only loaded', async () => {
    const items = [section('business', { state: 'missing', text: null }), judgment('statement:balance_sheet', { state: 'missing', level: null })]
    open({ items, status: {} })

    expect(await screen.findByRole('button', { name: 'Research this company' })).toBeVisible()
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Judge again' })).not.toBeInTheDocument()
  })

  it('says a company that is not loaded has nothing to read', async () => {
    open({ items: [], status: { loaded_at: null } })

    expect(await screen.findByText(/NKE is not loaded/)).toBeVisible()
    expect(screen.queryByRole('button', { name: /Research (this company|again)/ })).not.toBeInTheDocument()
  })
})

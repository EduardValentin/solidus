import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { ResearchItem } from '../../api/research.ts'
import { company, renderWithRouter, serve } from '../../testing.tsx'
import { ResearchOverview } from './ResearchOverview.tsx'
import { judgment, kinds, section } from './testing.ts'

const ITEMS = [
  section('business', { title: 'Business', needs_renewal: true, rests_on: 'FY2025' }),
  section('risks', { title: 'Risks', state: 'has_findings', findings_count: 2 }),
  section('calls/FY2025Q4', { title: 'Earnings call FY2025Q4' }),
  section('calls/FY2026Q1', { title: 'Earnings call FY2026Q1' }),
  judgment('statement:balance_sheet', { title: 'Balance sheet', level: 'watch' }),
  judgment('statement:income_statement', { title: 'Income statement', state: 'missing', level: null }),
  judgment('panel:7', { title: 'Revenue' }),
]

function open(items: ResearchItem[] = ITEMS, depth: 'loaded' | 'researched' | 'projected' = 'researched') {
  serve((_method, url) => {
    if (url.includes('/research?')) return { latest: {}, items, more: 0 }
    if (url.includes('/run-kinds')) return kinds
    return { runs: [], more: 0 }
  })
  return renderWithRouter(<ResearchOverview company={company({ depth })} />)
}

const PAGE = '/companies/NKE/research'

describe('ResearchOverview', () => {
  it('links each report and judgment to the research page', async () => {
    open()

    const reports = await screen.findByRole('list', { name: 'Reports' })
    expect(within(reports).getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual([
      `${PAGE}#section-business`,
      `${PAGE}#section-risks`,
      `${PAGE}#section-calls-FY2026Q1`,
    ])
    const listed = (name: RegExp) => within(reports).getByRole('link', { name }).closest('li')!
    expect(listed(/Business/)).toHaveTextContent(/Passed.*Needs renewal · rests on FY2025/)
    expect(listed(/Risks/)).toHaveTextContent('Withheld')
    expect(listed(/Earnings calls/)).toHaveTextContent('Earnings calls · 2 quarters')

    const judgments = screen.getByRole('list', { name: 'Financial judgments' })
    expect(
      within(judgments).getAllByRole('link').map((link) => [link.closest('li')!.textContent, link.getAttribute('href')]),
    ).toEqual([
      [expect.stringContaining('Watch'), `${PAGE}#judgment-statement-balance_sheet`],
      [expect.stringContaining('Not written'), `${PAGE}#judgment-statement-income_statement`],
    ])
    expect(screen.getByRole('link', { name: 'Read research' })).toHaveAttribute('href', PAGE)
  })

  it('shows no prose', async () => {
    open()

    await screen.findByRole('list', { name: 'Reports' })
    expect(screen.queryByText('The stored text.')).not.toBeInTheDocument()
    expect(document.querySelector('details')).toBeNull()
  })

  it('shows only the request for a company that is only loaded', async () => {
    const items = [
      section('business', { state: 'missing', text: null }),
      judgment('statement:balance_sheet', { state: 'missing', level: null }),
    ]
    open(items, 'loaded')

    expect(await screen.findByRole('button', { name: 'Research this company' })).toBeVisible()
    expect(screen.queryByRole('list')).not.toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('offers a first research to a company that only has a projection', async () => {
    open([section('business', { state: 'missing', text: null })], 'projected')

    expect(await screen.findByRole('button', { name: 'Research this company' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Research again' })).not.toBeInTheDocument()
  })

  it.each([
    ['section', section('business', { state: 'has_findings', findings_count: 1 })],
    ['judgment', judgment('panel:5', { state: 'has_findings', findings_count: 1 })],
  ])('keeps the request when the only item of a loaded company is a withheld %s', async (_kind, withheld) => {
    open([withheld, section('risks', { state: 'missing', text: null })], 'loaded')

    expect(await screen.findByRole('button', { name: 'Research this company' })).toBeVisible()
    expect(screen.queryByRole('list')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Read research' })).toHaveAttribute('href', PAGE)
  })

  it('says why the research could not be read', async () => {
    serve(() => new Response('{"error":"the database is down"}', { status: 500 }))
    vi.spyOn(console, 'error').mockImplementation(() => {})
    renderWithRouter(<ResearchOverview company={company({ depth: 'researched' })} />)

    expect(await screen.findByRole('alert')).toHaveTextContent('the database is down')
  })

  it('reads the research again after a failed read', async () => {
    let failing = true
    serve((_method, url) => {
      if (!url.includes('/research?')) return url.includes('/run-kinds') ? kinds : { runs: [], more: 0 }
      return failing
        ? Response.json({ error: 'the database is down' }, { status: 503 })
        : { latest: {}, items: ITEMS, more: 0 }
    })
    renderWithRouter(<ResearchOverview company={company({ depth: 'researched' })} />)
    await screen.findByRole('alert')

    failing = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('list', { name: 'Reports' })).toBeInTheDocument()
  })
})

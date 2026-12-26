import { screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { CompanyStatus } from '../../api/companies.ts'

import { thread } from '../../features/thread/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { QuestionsPage } from './QuestionsPage.tsx'

function open(ticker: string, status: Partial<CompanyStatus> = {}) {
  const fetched = serve((_method, url) => {
    if (url === `/api/companies/${ticker.toUpperCase()}`) {
      return { ...company({ ticker: ticker.toUpperCase(), ...status }), gaps: { groups: [] }, waiting: [], year_end_changes: [] }
    }
    if (url === '/api/companies') return [company()]
    if (url.includes('/layout')) return { tabs: [], panels: [], hidden: [], defaults: [] }
    if (url.includes('/thread')) return thread([])
    return { runs: [], more: 0 }
  })
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} })
  renderWithClient(
    <MemoryRouter initialEntries={[`/companies/${ticker}/questions`]}>
      <Routes>
        <Route path="/companies/:ticker/questions" element={<QuestionsPage />} />
      </Routes>
    </MemoryRouter>,
  )
  return fetched
}

describe('QuestionsPage', () => {
  it('offers the question field and the history of the company', async () => {
    open('nke')

    expect(await screen.findByRole('textbox', { name: 'Ask a new question about NIKE, Inc.' })).toBeVisible()
    expect(screen.getByRole('heading', { level: 1, name: 'NKE' })).toBeVisible()
    expect(await screen.findByText('No question yet.')).toBeVisible()
  })

  it('says a company that is still to be loaded is not loaded and asks nothing about it', async () => {
    const fetched = open('AAPL', { loaded_at: null })

    expect(await screen.findByText(/AAPL is not loaded/)).toBeVisible()
    expect(screen.getByRole('link', { name: 'Companies' })).toHaveAttribute('href', '/')
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Send' })).not.toBeInTheDocument()
    expect(fetched).not.toHaveBeenCalledWith(expect.stringContaining('/thread'), expect.anything())
  })

  it('says why the company could not be read', async () => {
    serve(() => new Response('{"error":"the database is down"}', { status: 500 }))
    vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} })
    renderWithClient(
      <MemoryRouter initialEntries={['/companies/NKE/questions']}>
        <Routes>
          <Route path="/companies/:ticker/questions" element={<QuestionsPage />} />
        </Routes>
      </MemoryRouter>,
    )

    expect(await screen.findByRole('alert')).toHaveTextContent('the database is down')
  })
})

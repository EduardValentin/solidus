import { screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it } from 'vitest'

import { thread } from '../../features/thread/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { QuestionsPage } from './QuestionsPage.tsx'

function open(ticker: string, companies = [company()]) {
  const fetched = serve((_method, url) => (url === '/api/companies' ? companies : thread([])))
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
  it('names the company in its title', async () => {
    open('nke')

    expect(await screen.findByRole('heading', { level: 1, name: 'NIKE, Inc. questions' })).toBeVisible()
    expect(document.title).toBe('NIKE, Inc. questions · Solidus')
  })

  it.each([
    ['is unknown', []],
    ['is still to be loaded', [company({ ticker: 'AAPL', loaded_at: null })]],
  ])('says a company that %s is not loaded and asks nothing about it', async (_, companies) => {
    const fetched = open('AAPL', companies)

    expect(await screen.findByText(/AAPL is not loaded/)).toBeVisible()
    expect(screen.getByRole('link', { name: 'Companies' })).toHaveAttribute('href', '/')
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Send' })).not.toBeInTheDocument()
    expect(fetched).not.toHaveBeenCalledWith(expect.stringContaining('/thread'), expect.anything())
  })

  it('says why the companies could not be read', async () => {
    serve(() => new Response('{"error":"the database is down"}', { status: 500 }))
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

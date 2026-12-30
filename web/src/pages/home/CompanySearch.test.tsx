import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { HomePage } from './HomePage.tsx'
import { MemoryRouter, useLocation } from 'react-router'
import { company, renderWithClient, serve } from '../../testing.tsx'

const MATCH = { ticker: 'NKE', name: 'NIKE, Inc.', loaded: false }

const job = (status: string, progress: string | null = null, error: string | null = null) => ({
  id: 7,
  status,
  progress,
  error,
})

const listed = (url: string) => (url.includes('/projections') ? { projections: [], total: 0, more: 0, rule: '' } : [])

function Address() {
  return <output>{useLocation().pathname}</output>
}

function renderPage() {
  return renderWithClient(
    <MemoryRouter>
      <HomePage /><Address />
    </MemoryRouter>,
  )
}

async function openSearch() {
  const user = userEvent.setup()
  await user.click(screen.getByRole('button', { name: 'Search companies' }))
  return { user, search: screen.getByRole('searchbox', { name: 'Company or ticker' }) }
}

async function searchAndLoad() {
  const { user, search } = await openSearch()
  await user.type(search, 'nik')
  await user.click(await screen.findByRole('button', { name: /NKE.*NIKE, Inc/ }))
  return user
}

describe('Company search', () => {
  it('shows a refusal with its reason', async () => {
    serve((method, url) => {
      if (method === 'POST') return new Response('{"error":"NKE files no US GAAP annual report"}', { status: 422 })
      return url.includes('/search') ? [MATCH] : listed(url)
    })
    renderPage()

    await searchAndLoad()

    const refusal = await screen.findByRole('alert')
    expect(refusal).toHaveTextContent('Refused')
    expect(refusal).toHaveTextContent('NKE files no US GAAP annual report')
    expect(screen.queryByRole('button', { name: /Retry|Add NIKE/ })).not.toBeInTheDocument()
  })

  it('shows why a load failed and loads again', async () => {
    let asked = 0
    serve((method, url) => {
      if (method === 'POST') return { ...job('queued'), id: ++asked }
      if (url === '/api/jobs/1') return { ...job('failed', null, 'the SEC did not answer'), id: 1 }
      if (url === '/api/jobs/2') return { ...job('running', 'Collecting statements'), id: 2 }
      return url.includes('/search') ? [MATCH] : listed(url)
    })
    renderPage()
    const user = await searchAndLoad()

    expect(await screen.findByRole('alert')).toHaveTextContent('the SEC did not answer')
    await user.click(screen.getByRole('button', { name: 'Retry loading NIKE, Inc.' }))

    expect(await screen.findByText('Collecting statements')).toBeVisible()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('opens the company as soon as its load finishes', async () => {
    serve((method, url) => {
      if (method === 'POST') return job('queued')
      if (url === '/api/jobs/7') return job('done')
      return url.includes('/search') ? [MATCH] : listed(url)
    })
    renderPage()

    await searchAndLoad()

    expect(await screen.findByText('/companies/NKE')).toBeVisible()
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('shows each progress text in order', async () => {
    let answered = job('queued')
    serve((method, url) => {
      if (method === 'POST') return job('queued')
      if (url === '/api/jobs/7') return answered
      return url.includes('/search') ? [MATCH] : listed(url)
    })
    const { client } = renderPage()
    await searchAndLoad()
    expect(await screen.findByText('Waiting')).toBeVisible()

    const reported = ['Collecting statements', 'Collecting documents', 'Collecting documents', 'Collecting the price']
    for (const progress of reported) {
      answered = job('running', progress)
      await act(() => client.refetchQueries({ queryKey: ['job', 7] }))
      await screen.findByText(progress)
    }

    const steps = within(screen.getByRole('list', { name: 'Progress of NIKE, Inc.' })).getAllByRole('listitem')
    expect(steps.map((step) => step.textContent)).toEqual([
      'Collecting statements',
      'Collecting documents',
      'Collecting the price',
    ])
    expect(screen.getByText('Running')).toBeVisible()
  })

  it('opens an existing company without requesting another load', async () => {
    const fetched = serve((_, url) => url.endsWith('nik') ? [{ ...MATCH, loaded: true }] : listed(url))
    renderPage()
    const { user, search } = await openSearch()

    await user.type(search, 'nik{Enter}')

    expect(await screen.findByText('/companies/NKE')).toBeVisible()
    expect(fetched.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
  })

  it('marks a match already loaded and says when none matches', async () => {
    serve((_, url) => (url.endsWith('nik') ? [{ ...MATCH, loaded: true }] : listed(url)))
    renderPage()
    const { user, search } = await openSearch()

    await user.type(search, 'nik')
    expect(await screen.findByText('Open')).toBeVisible()
    expect(screen.queryByRole('button', { name: /Add NIKE/ })).not.toBeInTheDocument()

    await user.type(search, 'x')
    expect(await screen.findByText('No matches for “nikx”.')).toBeVisible()
  })

  it('says why the search failed', async () => {
    serve((_, url) =>
      url.includes('/search') ? new Response('{"error":"the SEC did not answer"}', { status: 503 }) : listed(url),
    )
    renderPage()
    const { user, search } = await openSearch()

    await user.type(search, 'nik')

    expect(await screen.findByRole('alert')).toHaveTextContent('the SEC did not answer')
  })

  it('adds the loaded company to the list', async () => {
    let loaded = false
    serve((method, url) => {
      if (method === 'POST') return job('queued')
      if (url === '/api/jobs/7') {
        loaded = true
        return job('done')
      }
      if (url === '/api/companies') return loaded ? [company()] : []
      return url.includes('/search') ? [{ ...MATCH, loaded }] : listed(url)
    })
    renderPage()
    await screen.findByText(/No company yet/)

    const user = await searchAndLoad()
    await user.keyboard('{Escape}')

    expect(await screen.findByRole('rowheader', { name: /NKE/ })).toBeVisible()
  })

  it('keeps the focus in the field after a company is added', async () => {
    serve((method, url) => {
      if (method === 'POST' || url === '/api/jobs/7') return job('queued')
      return url.includes('/search') ? [MATCH] : listed(url)
    })
    renderPage()

    await searchAndLoad()

    expect(screen.getByRole('searchbox', { name: 'Company or ticker' })).toHaveFocus()
  })

  it('keeps the focus in the field when the search is tried again', async () => {
    let failing = true
    serve((_, url) => {
      if (!url.includes('/search')) return listed(url)
      return failing ? new Response('{"error":"the SEC did not answer"}', { status: 503 }) : [MATCH]
    })
    renderPage()
    const { user, search } = await openSearch()
    await user.type(search, 'nik')
    await screen.findByRole('alert')

    failing = false
    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('button', { name: /NKE.*NIKE, Inc/ })).toBeVisible()
    expect(search).toHaveFocus()
  })

  it('opens in the search field and returns focus to its button when closed', async () => {
    serve((_, url) => listed(url))
    renderPage()
    const user = userEvent.setup()

    await user.tab()
    await user.keyboard('{Enter}')
    await waitFor(() => expect(screen.getByRole('searchbox', { name: 'Company or ticker' })).toHaveFocus())
    await user.keyboard('{Escape}')

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Search companies' })).toHaveFocus()
  })
})

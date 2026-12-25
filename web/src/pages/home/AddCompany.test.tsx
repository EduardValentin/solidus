import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { AddCompany } from './AddCompany.tsx'
import { HomePage } from './HomePage.tsx'
import { MemoryRouter } from 'react-router'
import { company, renderWithClient, serve } from '../../testing.tsx'

const MATCH = { ticker: 'NKE', name: 'NIKE, Inc.', loaded: false }

const job = (status: string, progress: string | null = null, error: string | null = null) => ({
  id: 7,
  status,
  progress,
  error,
})

async function searchAndLoad() {
  const user = userEvent.setup()
  await user.click(screen.getByText('Add a company'))
  await user.type(screen.getByRole('searchbox', { name: 'Search SEC companies' }), 'nik')
  await user.click(await screen.findByRole('button', { name: 'Load NIKE, Inc.' }))
  return user
}

describe('AddCompany', () => {
  it('shows a refusal with its reason', async () => {
    serve((method) =>
      method === 'POST'
        ? new Response('{"error":"NKE files no US GAAP annual report"}', { status: 422 })
        : [MATCH],
    )
    renderWithClient(<AddCompany />)

    await searchAndLoad()

    const refusal = await screen.findByRole('alert')
    expect(refusal).toHaveTextContent('Refused')
    expect(refusal).toHaveTextContent('NKE files no US GAAP annual report')
    expect(screen.queryByRole('button', { name: /Load/ })).not.toBeInTheDocument()
  })

  it('shows why a load failed and loads again', async () => {
    let asked = 0
    serve((method, url) => {
      if (method === 'POST') return { ...job('queued'), id: ++asked }
      if (url === '/api/jobs/1') return { ...job('failed', null, 'the SEC did not answer'), id: 1 }
      if (url === '/api/jobs/2') return { ...job('running', 'Collecting statements'), id: 2 }
      return [MATCH]
    })
    renderWithClient(<AddCompany />)
    const user = await searchAndLoad()

    expect(await screen.findByRole('alert')).toHaveTextContent('the SEC did not answer')
    await user.click(screen.getByRole('button', { name: 'Load NIKE, Inc. again' }))

    expect(await screen.findByText('Collecting statements')).toBeVisible()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows a warning after the load', async () => {
    serve((method, url) => {
      if (method === 'POST') return job('queued')
      if (url === '/api/jobs/7') return job('done')
      if (url === '/api/companies')
        return [company({ warning: "a bank's statements do not fit the standard rows" })]
      return [MATCH]
    })
    renderWithClient(<AddCompany />)

    await searchAndLoad()

    expect(await screen.findByText("a bank's statements do not fit the standard rows")).toBeVisible()
    expect(screen.getByText('Loaded')).toBeVisible()
  })

  it('shows each progress text in order', async () => {
    let answered = job('queued')
    serve((method, url) => {
      if (method === 'POST') return job('queued')
      if (url === '/api/jobs/7') return answered
      return [MATCH]
    })
    const { client } = renderWithClient(<AddCompany />)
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

  it('marks a match already loaded and says when none matches', async () => {
    serve((_, url) => (url.endsWith('nik') ? [{ ...MATCH, loaded: true }] : []))
    renderWithClient(<AddCompany />)
    const user = userEvent.setup()
    await user.click(screen.getByText('Add a company'))
    const search = screen.getByRole('searchbox', { name: 'Search SEC companies' })

    await user.type(search, 'nik')
    expect(await screen.findByText('Loaded')).toBeVisible()
    expect(screen.queryByRole('button', { name: /Load/ })).not.toBeInTheDocument()

    await user.type(search, 'x')
    expect(await screen.findByText('No company at the SEC matches “nikx”.')).toBeVisible()
  })

  it('says why the search failed', async () => {
    serve(() => new Response('{"error":"the SEC did not answer"}', { status: 503 }))
    renderWithClient(<AddCompany />)
    const user = userEvent.setup()
    await user.click(screen.getByText('Add a company'))

    await user.type(screen.getByRole('searchbox', { name: 'Search SEC companies' }), 'nik')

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
      return [{ ...MATCH, loaded }]
    })
    renderWithClient(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )
    await screen.findByText('No company yet. Add one below.')

    await searchAndLoad()

    expect(await screen.findByRole('rowheader', { name: /NKE/ })).toBeVisible()
  })

  it('opens and closes by keyboard', async () => {
    renderWithClient(<AddCompany />)
    const user = userEvent.setup()
    const search = screen.getByLabelText('Search SEC companies')
    expect(search).not.toBeVisible()

    await user.tab()
    const summary = screen.getByText('Add a company')
    expect(summary.tagName).toBe('SUMMARY')
    expect(summary).toHaveFocus()

    // A browser clicks a focused summary on Enter and Space; jsdom only does the toggling.
    await user.click(summary)
    expect(search).toBeVisible()
    await user.tab()
    expect(search).toHaveFocus()

    await user.click(summary)
    expect(search).not.toBeVisible()
  })
})

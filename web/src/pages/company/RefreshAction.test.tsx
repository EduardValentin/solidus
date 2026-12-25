import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { calm, job, openCompany } from './testing.tsx'

describe('RefreshAction', () => {
  it("shows the job's progress and reads the page again when it ends", async () => {
    let jobs = [job({ status: 'running', progress: 'Collecting documents' })]
    let asked_ = false
    const { client, asked } = openCompany((method, url) => {
      if (method === 'POST' && url.endsWith('/refresh')) {
        asked_ = true
        return job()
      }
      if (url.includes('/jobs/7')) return jobs[0] ?? job({ status: 'done' })
      if (url.endsWith('/api/companies/NKE') && asked_) return { ...calm, jobs }
    })
    await screen.findAllByText('FY2024 – FY2026')
    const refresh = screen.getByRole('button', { name: 'Refresh' })

    await userEvent.click(refresh)

    expect(await screen.findByRole('region', { name: 'Status' })).toHaveTextContent('Refreshing: waiting')
    expect(refresh).toHaveAttribute('aria-disabled', 'true')
    await act(() => client.refetchQueries({ queryKey: ['company', 'NKE'] }))
    await vi.waitFor(() =>
      expect(screen.getByRole('region', { name: 'Status' })).toHaveTextContent('Refreshing: Collecting documents'),
    )
    const [layouts, panels] = [asked('/layout').length, asked('/panels/1/data').length]

    jobs = []
    await act(() => client.refetchQueries({ queryKey: ['company', 'NKE'] }))

    await vi.waitFor(() => expect(asked('/layout').length).toBeGreaterThan(layouts))
    expect(asked('/panels/1/data').length).toBeGreaterThan(panels)
    expect(screen.queryByRole('region', { name: 'Status' })).toBeNull()
    expect(refresh).toHaveAttribute('aria-disabled', 'false')
  })

  it('refreshes beside an agent run and reads the page again before the run ends', async () => {
    const run = job({ id: 8, kind: 'agent_run', status: 'running' })
    let jobs = [run]
    const { client, asked, fetched } = openCompany((method, url) => {
      if (method === 'POST') {
        jobs = [run, job()]
        return job()
      }
      if (url.includes('/jobs/7')) return jobs[1] ?? job({ status: 'done' })
      if (url.endsWith('/api/companies/NKE')) return { ...calm, jobs }
    })
    await screen.findAllByText('FY2024 – FY2026')
    const refresh = screen.getByRole('button', { name: 'Refresh' })
    expect(refresh).toHaveAttribute('aria-disabled', 'false')

    await userEvent.click(refresh)

    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/refresh', expect.objectContaining({ method: 'POST' }))
    await vi.waitFor(() => expect(refresh).toHaveAttribute('aria-disabled', 'true'))
    const [layouts, panels] = [asked('/layout').length, asked('/panels/1/data').length]

    jobs = [run]
    await act(() => client.refetchQueries({ queryKey: ['company', 'NKE'] }))

    await vi.waitFor(() => expect(asked('/layout').length).toBeGreaterThan(layouts))
    expect(asked('/panels/1/data').length).toBeGreaterThan(panels)
    expect(screen.getByRole('region', { name: 'Status' })).toHaveTextContent('Agent run')
    expect(refresh).toHaveAttribute('aria-disabled', 'false')
  })

  it('says why a refresh failed', async () => {
    openCompany((method, url) => {
      if (method === 'POST') return job()
      if (url.includes('/jobs/7')) return job({ status: 'failed', error: 'the SEC did not answer' })
    })

    await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('The refresh failed: the SEC did not answer')
  })
})

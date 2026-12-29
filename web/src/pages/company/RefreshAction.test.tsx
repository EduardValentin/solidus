import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { calm, job, openCompany } from './testing.tsx'

async function refreshAction() {
  await userEvent.click(screen.getByRole('button', { name: 'Company actions' }))
  return screen.findByRole('button', { name: 'Refresh' })
}

describe('RefreshAction', () => {
  it('keeps All time aligned with a longer or shorter price history after refresh', async () => {
    const { client } = openCompany((_, url) => url.endsWith('/figures/resolve') ? { points: [] } : undefined)
    await screen.findAllByRole('slider', { name: /FY2024 – FY2026/ })
    const refreshPrices = (count: number) => act(async () => {
      client.setQueryData(['market', 'NKE', 'prices'], {
        source: 'Example',
        history: {
          days: Array.from({ length: count }, (_, i) => '2025-01-0' + (i + 1)),
          close: Array.from({ length: count }, (_, i) => 10 + i),
          low: 10, high: 9 + count, averages: {}, change_pct: null,
          performance: { all: { start: 0, change_pct: 10 * (count - 1) } },
        },
      })
    })
    await refreshPrices(4)
    await userEvent.click(await screen.findByRole('button', { name: /All time/ }))

    for (const count of [5, 2]) {
      await refreshPrices(count)
      await vi.waitFor(() => {
        const plot = screen.getByRole('slider', { name: 'Daily closing price' })
        expect(plot).toHaveAttribute('aria-valuemax', String(count))
        expect(plot.getAttribute('aria-valuetext')).toContain(count + ' Jan 2025')
      })
    }
  })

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
    await screen.findAllByRole('slider', { name: /FY2024 – FY2026/ })
    const refresh = await refreshAction()

    await userEvent.click(refresh)

    expect(await screen.findByRole('region', { name: 'Status' })).toHaveTextContent('Refreshing: waiting')
    expect(await refreshAction()).toHaveAttribute('aria-disabled', 'true')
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
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeEnabled()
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
    await screen.findAllByRole('slider', { name: /FY2024 – FY2026/ })
    const refresh = await refreshAction()
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeEnabled()

    await userEvent.click(refresh)

    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/refresh', expect.objectContaining({ method: 'POST' }))
    expect(await refreshAction()).toHaveAttribute('aria-disabled', 'true')
    const [layouts, panels] = [asked('/layout').length, asked('/panels/1/data').length]

    jobs = [run]
    await act(() => client.refetchQueries({ queryKey: ['company', 'NKE'] }))

    await vi.waitFor(() => expect(asked('/layout').length).toBeGreaterThan(layouts))
    expect(asked('/panels/1/data').length).toBeGreaterThan(panels)
    expect(screen.getByRole('region', { name: 'Status' })).toHaveTextContent('Agent run')
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeEnabled()
  })

  it('says why a refresh failed', async () => {
    openCompany((method, url) => {
      if (method === 'POST') return job()
      if (url.includes('/jobs/7')) return job({ status: 'failed', error: 'the SEC did not answer' })
    })

    await screen.findAllByRole('slider', { name: /FY2024 – FY2026/ })
    await userEvent.click(await refreshAction())

    expect(await screen.findByRole('alert')).toHaveTextContent('The refresh failed: the SEC did not answer')
  })
})

import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { StatusBanner } from './StatusBanner.tsx'
import { calm, job } from './testing.tsx'

describe('StatusBanner', () => {
  it('lists gaps, what waits, jobs and the warning', () => {
    serve(() => ({ runs: [], more: 0 }))
    renderWithClient(
      <StatusBanner
        onStarted={() => {}}
        company={{
          ...calm,
          warning: 'A bank does not fit the standard rows.',
          waiting: ['FY2026 Q2 filed, 3 KPIs not yet read'],
          jobs: [job({ status: 'running', progress: 'Collecting documents' })],
          gaps: {
            line_items: [{ line_item: 'operating_income', problem: 'no source', fiscal_years: [2017, 2018, 2019, 2026] }],
            breakdowns: ['regions'],
          },
        }}
      />,
    )
    const banner = screen.getByRole('region', { name: 'Status' })

    expect(banner).toHaveTextContent('Gaps')
    expect(banner).toHaveTextContent('Gap in operating income: no source (FY2017 – FY2019, FY2026)')
    expect(banner).toHaveTextContent('Gap: no revenue breakdown by regions')
    expect(banner).toHaveTextContent('FY2026 Q2 filed, 3 KPIs not yet read')
    expect(banner).toHaveTextContent('Refreshing: Collecting documents')
    expect(banner.querySelector('[aria-live="polite"]')?.lastElementChild).toHaveTextContent('Refreshing: ')
    expect(banner).toHaveTextContent('A bank does not fit the standard rows.')
  })

  it('names each kind of waiting job', () => {
    const kinds = ['load_company', 'refresh_company', 'agent_run']
    renderWithClient(<StatusBanner onStarted={() => {}} company={{ ...calm, jobs: kinds.map((kind, id) => job({ id, kind })) }} />)
    const banner = screen.getByRole('region', { name: 'Status' })

    expect(banner).toHaveTextContent('Loading: waiting')
    expect(banner).toHaveTextContent('Refreshing: waiting')
    expect(banner).toHaveTextContent('Agent run: waiting')
  })

  it('says that a running job without progress is working', () => {
    const jobs = [job({ kind: 'agent_run', status: 'running' })]
    renderWithClient(<StatusBanner onStarted={() => {}} company={{ ...calm, jobs }} />)

    expect(screen.getByRole('region', { name: 'Status' })).toHaveTextContent('Agent run: working')
  })
})

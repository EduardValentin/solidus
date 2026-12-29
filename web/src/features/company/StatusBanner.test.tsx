import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderWithClient } from '../../testing.tsx'
import { StatusBanner } from './StatusBanner.tsx'
import { calm, job } from './testing.ts'

describe('StatusBanner', () => {
  it('lists what waits, jobs and the warning', () => {
    renderWithClient(
      <StatusBanner

        company={{
          ...calm,
          warning: 'A bank does not fit the standard rows.',
          waiting: ['FY2026 Q2 filed, 3 KPIs not yet read'],
          jobs: [job({ status: 'running', progress: 'Collecting documents' })],
        }}
      />,
    )
    const banner = screen.getByRole('region', { name: 'Status' })

    expect(banner).toHaveTextContent('FY2026 Q2 filed, 3 KPIs not yet read')
    expect(banner).toHaveTextContent('Refreshing: Collecting documents')
    expect(banner.lastElementChild).toHaveTextContent('Refreshing: ')
    expect(banner).toHaveTextContent('A bank does not fit the standard rows.')
  })

  it('says that the fiscal year end moved', () => {
    const moved = 'The fiscal year end moved from 31 December to 31 March.'
    renderWithClient(<StatusBanner company={{ ...calm, year_end_changes: [moved] }} />)

    expect(screen.getByRole('region', { name: 'Status' })).toHaveTextContent(moved)
  })

  it('leaves the gaps to the count beside the name', () => {
    const { container } = renderWithClient(<StatusBanner company={{ ...calm, gaps: { groups: [{ sentence: '1 revenue breakdown is missing', entries: [{ label: 'No revenue breakdown by region', fiscal_years: [] }] }] } }} />)

    expect(container).toBeEmptyDOMElement()
  })

  it('names each kind of waiting job', () => {
    const kinds = ['load_company', 'refresh_company', 'agent_run']
    renderWithClient(<StatusBanner company={{ ...calm, jobs: kinds.map((kind, id) => job({ id, kind })) }} />)
    const banner = screen.getByRole('region', { name: 'Status' })

    expect(banner).toHaveTextContent('Loading')
    expect(banner).toHaveTextContent('Refreshing')
    expect(banner).toHaveTextContent('Agent run')
    expect(banner).not.toHaveTextContent('Agent run: waiting')
  })

  it('shows the running status once without a progress message', () => {
    const jobs = [job({ kind: 'agent_run', status: 'running' })]
    renderWithClient(<StatusBanner company={{ ...calm, jobs }} />)

    expect(screen.getByRole('region', { name: 'Status' })).toHaveTextContent(/Running\s*Agent run/)
  })
})

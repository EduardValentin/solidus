import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StatusBanner } from './StatusBanner.tsx'
import { calm, job } from './testing.tsx'

describe('StatusBanner', () => {
  it('lists gaps, what waits, jobs and the warning', () => {
    render(
      <StatusBanner
        company={{
          ...calm,
          warning: 'A bank does not fit the standard rows.',
          waiting: ['FY2026 Q2 filed, 3 KPIs not yet read'],
          jobs: [job({ status: 'running', progress: 'Collecting documents' })],
          gaps: {
            line_items: [
              { line_item: 'cfo', label: 'Cash flow from operations', problem: 'no source found', fiscal_years: [2017, 2018, 2019, 2026] },
            ],
            breakdowns: ['regions'],
          },
        }}
      />,
    )
    const banner = screen.getByRole('region', { name: 'Status' })

    expect(banner).toHaveTextContent('Gaps')
    expect(banner).toHaveTextContent('1 line item and 1 revenue breakdown have gaps.')
    const list = within(banner).getByRole('list', { hidden: true })
    expect(list).toHaveTextContent('Cash flow from operations: no source found (FY2017 – FY2019, FY2026)')
    expect(list).toHaveTextContent('No revenue breakdown by region')
    expect(list).not.toBeVisible()
    expect(banner).toHaveTextContent('FY2026 Q2 filed, 3 KPIs not yet read')
    expect(banner).toHaveTextContent('Refreshing: Collecting documents')
    expect(banner.lastElementChild).toHaveTextContent('Refreshing: ')
    expect(banner).toHaveTextContent('A bank does not fit the standard rows.')
  })

  it('says a lone gap in one sentence', () => {
    render(<StatusBanner company={{ ...calm, gaps: { line_items: [], breakdowns: ['channels'] } }} />)

    expect(screen.getByText('No revenue breakdown by sales channel')).toBeVisible()
    expect(screen.queryByRole('list')).not.toBeInTheDocument()
  })

  it('names each kind of waiting job', () => {
    const kinds = ['load_company', 'refresh_company', 'agent_run']
    render(<StatusBanner company={{ ...calm, jobs: kinds.map((kind, id) => job({ id, kind })) }} />)
    const banner = screen.getByRole('region', { name: 'Status' })

    expect(banner).toHaveTextContent('Loading: waiting')
    expect(banner).toHaveTextContent('Refreshing: waiting')
    expect(banner).toHaveTextContent('Agent run: waiting')
  })
})

import { render, screen } from '@testing-library/react'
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
            line_items: [{ line_item: 'operating_income', problem: 'no source', fiscal_years: [2025, 2026] }],
            breakdowns: ['regions'],
          },
        }}
      />,
    )
    const banner = screen.getByRole('region', { name: 'Status' })

    expect(banner).toHaveTextContent('Gaps')
    expect(banner).toHaveTextContent('Gap in operating income: no source (FY2025, FY2026)')
    expect(banner).toHaveTextContent('Gap: no revenue breakdown by regions')
    expect(banner).toHaveTextContent('FY2026 Q2 filed, 3 KPIs not yet read')
    expect(banner).toHaveTextContent('Refreshing: Collecting documents')
    expect(banner).toHaveTextContent('A bank does not fit the standard rows.')
  })
})

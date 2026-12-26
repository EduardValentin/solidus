import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { CaseSummary } from './CaseSummary.tsx'
import { projection, unvaluedCase, valuedCase } from './testing.ts'

const column = (name: string) => {
  const place = screen.getAllByRole('columnheader').findIndex((each) => each.textContent === name)
  return screen
    .getAllByRole('row')
    .slice(1)
    .map((row) => within(row).getAllByRole('cell')[place].textContent)
}

describe('CaseSummary', () => {
  it('shows the return with its sign and the last year of each case', () => {
    const bear = { ...valuedCase('bear'), yearly_return_pct: -2 }
    render(<CaseSummary projection={projection({ cases: [valuedCase('bull'), valuedCase('base'), bear] })} />)

    expect(column('Base')).toEqual(['+8.4%', '$100.00', '52,000', '$2.40'])
    expect(column('Bear')[0]).toBe('−2.0%')
    expect(screen.getByText(/FY2031/)).toBeInTheDocument()
  })

  it('shows dashes for a case without values', () => {
    render(<CaseSummary projection={projection({ cases: [unvaluedCase('bull'), valuedCase('base')] })} />)

    expect(column('Bull')).toEqual(['—', '—', '—', '—'])
    expect(column('Bear')).toEqual(['—', '—', '—', '—'])
  })

  it('lists no warnings when the service gives none', () => {
    render(<CaseSummary projection={projection()} />)

    expect(screen.queryByRole('list')).not.toBeInTheDocument()
  })
})

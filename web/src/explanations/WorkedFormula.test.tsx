import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { formula, input } from './testing.ts'
import { WorkedFormula } from './WorkedFormula.tsx'

const rows = () => screen.getAllByRole('row').map((row) => row.textContent)

describe('WorkedFormula', () => {
  it("shows the formula with this company's inputs and the result", () => {
    render(<WorkedFormula ticker="NKE" periodType="FY" unit="percent" formula={formula()} />)

    expect(screen.getByText('net_income / equity')).toBeInTheDocument()
    expect(screen.getByText('net_income')).toBeVisible()
    expect(screen.getByText('equity')).toBeVisible()
    expect(rows()).toEqual(['InputValue', 'Net income3,219 USD millions', 'Equity14,000 USD millions'])
    expect(screen.getByText('Result, FY2026: 23.1%')).toBeInTheDocument()
  })

  it('marks an input counted as zero', () => {
    const debt = input({ label: 'Current debt', value: null, text: 'not reported', counted_as_zero: true })

    render(<WorkedFormula ticker="NKE" periodType="Q" unit="USD" formula={formula({ fiscal_quarter: 2, inputs: [debt] })} />)

    expect(rows()[1]).toBe('Current debtnot reported, counted as zero')
    expect(screen.getByRole('heading')).toHaveTextContent('How it was worked out for NKE, FY2026 Q2')
  })
})

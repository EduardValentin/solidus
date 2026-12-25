import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import type { CaseName, Projection } from '../../api/projections.ts'
import { renderWithRouter } from '../../testing.tsx'
import { ProjectionTable } from './ProjectionTable.tsx'
import { projection, unvaluedCase, valuedCase } from './testing.ts'

const show = (answer: Projection = projection(), shown: CaseName = 'base') =>
  renderWithRouter(<ProjectionTable projection={answer} case={shown} />, { at: '/companies/NKE/projection' })

const row = (name: string) => document.getElementById(`row-${name}`)!.closest('tr')!

const cells = (name: string) =>
  within(row(name))
    .getAllByRole('cell')
    .map((cell) => cell.textContent)

describe('ProjectionTable', () => {
  it('shows the base year beside the five projected years', () => {
    show()

    expect(screen.getAllByRole('columnheader').map((heading) => heading.textContent)).toEqual([
      'Figure',
      'FY2026',
      'FY2027',
      'FY2028',
      'FY2029',
      'FY2030',
      'FY2031',
    ])
    expect(cells('revenue')).toEqual(['46,398', '48,000', '49,000', '50,000', '51,000', '52,000'])
    expect(cells('growth')).toEqual(['—', '3.0%', '3.0%', '3.0%', '2.0%', '2.0%'])
    expect(cells('share_price')).toEqual(['—', '—', '—', '—', '—', '$100.00'])
    expect(within(row('revenue')).getByRole('rowheader')).toHaveTextContent('US dollars, millions')
  })

  it("shows a computed row's formula and links to its inputs", async () => {
    show()
    const heading = within(row('gross_profit')).getByRole('rowheader')

    expect(heading).toHaveTextContent('revenue * gross_margin / 100')
    expect(heading).toHaveTextContent('Computed from other figures')
    const link = within(heading).getByRole('link', { name: 'Gross margin' })
    expect(link).toHaveAttribute('href', '/companies/NKE/projection#row-gross_margin')

    await userEvent.click(link)

    expect(within(row('gross_margin')).getByRole('rowheader')).toHaveFocus()
  })

  it('notes each computed figure once, and no assumption', () => {
    show()

    expect(within(row('eps')).getAllByText('Computed from other figures')).toHaveLength(1)
    expect(within(row('yearly_return_pct')).getAllByText('Computed from other figures')).toHaveLength(1)
    expect(within(row('growth')).queryByText('Computed from other figures')).not.toBeInTheDocument()
    expect(within(row('eps')).queryByRole('link')).not.toBeInTheDocument()
  })

  it('a case without values says so', () => {
    show(projection({ cases: [valuedCase('bull'), valuedCase('base'), unvaluedCase('bear')] }), 'bear')

    expect(screen.getByText('The bear case has no values yet.')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})

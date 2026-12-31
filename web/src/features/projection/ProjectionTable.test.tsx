import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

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
  })

  it('names a unit under a row only where its figures do not show it', () => {
    show()

    expect(within(row('revenue')).getByRole('rowheader')).toHaveTextContent('US dollars, millions')
    for (const name of ['growth', 'eps', 'share_price', 'yearly_return_pct']) {
      expect(within(row(name)).getByRole('rowheader')).not.toHaveTextContent(/percent|US dollars/)
    }
  })

  it("explains a computed row's formula and leads to its inputs", async () => {
    show()

    await userEvent.click(screen.getByRole('button', { name: 'Explain Gross profit' }))
    const dialog = screen.getByRole('dialog', { name: 'Gross profit' })
    expect(dialog).toHaveTextContent('US dollars, millions')
    expect(dialog).toHaveTextContent('Calculated')
    expect(dialog).toHaveTextContent('revenue * gross_margin / 100')
    const link = within(dialog).getByRole('link', { name: 'Gross margin' })
    expect(link).toHaveAttribute('href', '/companies/NKE/projection#row-gross_margin')

    await userEvent.click(link)

    await waitFor(() => expect(document.getElementById('row-gross_margin')).toHaveFocus())
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('offers an explanation for computed rows alone', async () => {
    show()

    expect(within(row('growth')).queryByRole('button', { name: 'Explain Growth' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Explain Earnings per share' }))

    const dialog = screen.getByRole('dialog', { name: 'Earnings per share' })
    expect(dialog).toHaveTextContent('US dollars per share')
    expect(within(dialog).getAllByText('Calculated')).toHaveLength(1)
    expect(within(dialog).queryByRole('link')).not.toBeInTheDocument()
  })

  it('asks the agent about a row by keyboard, and about one year by right-click', async () => {
    const asked = vi.fn()
    renderWithRouter(<ProjectionTable projection={projection()} case="base" onAsk={asked} />, {
      at: '/companies/NKE/projection',
    })

    screen.getByRole('button', { name: 'Growth: ask the agent' }).focus()
    await userEvent.keyboard('{Enter}')
    expect(asked).toHaveBeenLastCalledWith('growth', undefined, expect.any(HTMLElement))

    fireEvent.contextMenu(screen.getByRole('button', { name: 'Growth, FY2028: 3.0%' }))
    expect(asked).toHaveBeenLastCalledWith('growth', 2028, expect.any(HTMLElement))

    await userEvent.click(within(row('revenue')).getByText('49,000'))
    expect(asked).toHaveBeenLastCalledWith('revenue', 2028, expect.any(HTMLElement))
  })

  it('a case without values says so', () => {
    show(projection({ cases: [valuedCase('bull'), valuedCase('base'), unvaluedCase('bear')] }), 'bear')

    expect(screen.getByText('The bear case has no values yet.')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})

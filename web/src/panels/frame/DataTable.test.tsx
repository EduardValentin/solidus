import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { explanation } from '../../features/explanations/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { panelData, series } from '../testing.ts'
import { DataTable } from './DataTable.tsx'

const headers = () => screen.getAllByRole('columnheader').map((cell) => cell.textContent)
const row = (name: RegExp) =>
  within(screen.getByRole('row', { name }))
    .getAllByRole('cell')
    .map((cell) => cell.textContent)

describe('DataTable', () => {
  it('draws series as rows and periods as columns, newest first, with the unit in the corner', () => {
    render(<DataTable title="Revenue" data={panelData()} />)

    expect(screen.getByRole('region', { name: 'Revenue' })).toHaveAttribute('tabindex', '0')
    expect(headers()).toEqual(['USD millions', 'FY2026', 'FY2025', 'FY2024'])
    expect(row(/Revenue/)).toEqual(['3', '2', '1'])
  })

  it('puts each unit in its row label when they differ, and leaves a missing series out', () => {
    render(
      <DataTable
        title="Revenue"
        data={panelData({
          series: [
            series([1, 2, 3]),
            series([4, 5, 6], { key: 'margin', label: 'Gross margin', unit: 'percent' }),
            series([], { key: 'stores', label: 'Stores', missing: 'NKE reports no stores' }),
          ],
        })}
      />,
    )

    expect(screen.getAllByRole('rowheader').map((cell) => cell.textContent)).toEqual([
      'Revenue (USD millions)',
      'Gross margin (%)',
    ])
    expect(headers()[0]).toBe('Figure')
  })

  const revenue = series([1, 2, 3], { figure: { source: 'line_item', name: 'revenue' } })
  const ratio = series([4, 5, 6], { key: 'ratio', label: 'Ratio' })

  it('gives each row that is a figure an explain control, and a row that is no figure none', () => {
    renderWithClient(<DataTable title="Revenue" data={panelData({ series: [revenue, ratio] })} />)

    expect(screen.getAllByRole('button').map((each) => each.textContent)).toEqual(['ⓘExplain Revenue'])
    expect(screen.getByRole('rowheader', { name: 'Ratio' })).toHaveTextContent(/^Ratio$/)
  })

  it('opens the explanation right after its row, one cell across all columns', async () => {
    const fetched = serve(() => explanation())
    renderWithClient(<DataTable title="Revenue" data={panelData({ series: [revenue, ratio] })} />)
    const control = screen.getByRole('button', { name: 'Explain Revenue' })
    expect(control).toHaveAttribute('aria-expanded', 'false')
    expect(fetched).not.toHaveBeenCalled()

    await userEvent.click(control)

    expect(control).toHaveAttribute('aria-expanded', 'true')
    const heading = await screen.findByRole('heading', { name: 'Return on equity' })
    const opened = heading.closest('td')!
    expect(opened).toHaveAttribute('colspan', '4')
    expect(opened.parentElement!.previousElementSibling).toBe(control.closest('tr'))
  })

  it('closes on Escape from inside and returns to the control', async () => {
    serve(() => explanation())
    renderWithClient(<DataTable title="Revenue" data={panelData({ series: [revenue] })} />)
    const control = screen.getByRole('button', { name: 'Explain Revenue' })
    await userEvent.click(control)
    await userEvent.keyboard('{Escape}')
    expect(control).toHaveAttribute('aria-expanded', 'false')
    expect(control).toHaveFocus()
  })

  it.each([
    ['the period of the page when the panel follows it', true, null, 'Q'],
    ['FY for annual values when the panel ignores the page', false, null, 'FY'],
    ['Q for quarterly values when the panel ignores the page', false, 4, 'Q'],
  ])('asks for %s', async (_, follows_period_switch, fiscal_quarter, asked) => {
    const fetched = serve(() => explanation())
    const periods = [{ fiscal_year: 2026, fiscal_quarter, period_end: null, label: 'Latest', after_transition: null }]
    const data = panelData({ period_type: 'Q', follows_period_switch, periods })
    renderWithClient(<DataTable title="Revenue" data={{ ...data, series: [{ ...revenue, points: revenue.points.slice(2) }] }} />)

    await userEvent.click(screen.getByRole('button', { name: 'Explain Revenue' }))

    expect(fetched).toHaveBeenCalledExactlyOnceWith(expect.stringMatching(`period_type=${asked}$`), expect.anything())
  })
})

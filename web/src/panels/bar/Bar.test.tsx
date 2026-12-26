import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithClient } from '../../testing.tsx'
import { marks, markLabels, periodTicks, valueAxes } from '../chart/testing.ts'
import { absent, panelData, series, table as builtTable, years } from '../testing.ts'
import { Bar } from './Bar.tsx'

const billions = (...values: number[]) => values.map((value) => value * 1e9)
const cash = series(billions(3.8, 4.2, 4.5, 8.3, 9.9, 8.6, 7.4), { key: 'cash', label: 'Cash' })
const debt = series(billions(2.4, 1, 0.2, 0.4, 3.6, 4.4, 3.2), { key: 'debt', label: 'Debt' })
const data = panelData({ type: 'bar', title: 'Cash and debt', periods: years(7), series: [cash, debt] })

describe('Bar', () => {
  it('draws the five latest periods at trend', () => {
    const { container } = render(<Bar data={data} level="trend" stacked={false} />)

    expect(periodTicks(container)).toEqual(['’22', '’23', '’24', '’25', '’26'])
    expect(marks(container, 'bar')).toHaveLength(10)
    expect(markLabels(container)).toEqual(expect.arrayContaining(['7.4', '3.2']))
    expect(screen.getByText('Cash ($B)')).toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('draws the same range at all data, and the exact values of every period', () => {
    const { container } = render(<Bar data={data} level="all_data" stacked={false} />)

    expect(marks(container, 'bar')).toHaveLength(10)
    expect(screen.getAllByRole('columnheader')[1]).toHaveTextContent('FY2026')
    expect(screen.getByRole('row', { name: /^Cash 7400000000 8600000000/ })).toBeInTheDocument()
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { key: 'debt', label: 'Debt', unit: null, missing: 'NKE has no figure debt' })
    const { container } = render(<Bar data={{ ...data, series: [cash, missing] }} level="trend" stacked={false} />)

    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('NKE has no figure debt')).toBeInTheDocument()
    expect(marks(container, 'bar')).toHaveLength(5)
  })

  it('groups a missing series and absent points under a single disclosure', () => {
    const missing = series([], { key: 'debt', label: 'Debt', unit: null, missing: 'No debt figure' })
    const shown = { ...data, series: [absent(cash, [6]), missing] }
    render(<Bar data={shown} level="trend" stacked={false} />)
    expect(screen.getAllByRole('button', { name: 'Notes' })).toHaveLength(1)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('Cash: not reported in FY2026')).toBeInTheDocument()
    expect(screen.getByText('No debt figure')).toBeInTheDocument()
  })

  it.each([false, true])('leaves a value not reported out and says so (stacked: %s)', (stacked) => {
    const shown = { ...data, series: [cash, absent(debt, [2, 3, 4, 5, 6])] }
    const { container } = render(<Bar data={shown} level="trend" stacked={stacked} />)

    expect(marks(container, 'bar')).toHaveLength(5)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('Debt: not reported')).toBeInTheDocument()
  })

  it('shows the members beside a stacked breakdown', () => {
    const members = [
      { label: 'Wholesale', text: '28,058', share_pct: 60.5, growth_pct: 4.9, compared_with: 'FY2025' },
      { label: 'Direct', text: '18,197', share_pct: 39.2, growth_pct: -6.6, compared_with: 'FY2025' },
      { label: 'Other', text: '143', share_pct: null, growth_pct: null, compared_with: null },
    ]
    const table = {
      name: 'revenue_by_channel',
      title: 'Revenue by channel',
      columns: ['', 'FY2025', 'FY2026'],
      rows: [
        { figure: null, cells: ['Wholesale', '26,758', '28,058'].map((text) => ({ text, value: null, unit: null })) },
      ],
      preview_rows: [],
      notes: [],
    }
    const breakdown = { ...data, members, table }
    const { rerender } = render(<Bar data={breakdown} level="trend" stacked />)

    expect(screen.getByRole('columnheader', { name: 'FY2026 (USD millions)' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'Share of revenue' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'vs FY2025' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Wholesale 28,058 60.5% +4.9%' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Direct 18,197 39.2% −6.6%' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Other 143 — —' })).toBeInTheDocument()

    rerender(<Bar data={breakdown} level="all_data" stacked />)
    expect(screen.getByRole('region', { name: 'Revenue by channel' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Wholesale 28,058 26,758' })).toBeInTheDocument()
    expect(screen.getByRole('rowheader', { name: 'Wholesale' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'USD millions, %' })).toBeInTheDocument()
  })

  it('gives a member the same swatch in the legend and both tables, also while its series is off', async () => {
    const wholesale = series(billions(1, 2), { key: 'channels/Wholesale', label: 'Wholesale' })
    const direct = series(billions(3, 4), { key: 'channels/Direct', label: 'Direct' })
    const members = ['Wholesale', 'Direct'].map((label) => ({
      label,
      text: '1',
      share_pct: 50,
      growth_pct: null,
      compared_with: null,
    }))
    const table = builtTable(
      ['', 'FY2026'],
      [
        ['Wholesale', 2],
        ['Direct', 4],
      ],
    )
    const shown = { ...data, periods: years(2), series: [wholesale, direct], members, table }
    const fillOf = (element: HTMLElement) => element.querySelector('svg rect')!.getAttribute('fill')
    const { rerender } = render(<Bar data={shown} level="trend" stacked />)
    const legend = screen.getByRole('button', { name: 'Direct ($B)' })
    const fill = fillOf(legend)

    await userEvent.click(legend)

    expect(fillOf(screen.getByRole('rowheader', { name: 'Direct' }))).toBe(fill)
    rerender(<Bar data={shown} level="all_data" stacked />)
    expect(fillOf(screen.getByRole('rowheader', { name: 'Direct' }))).toBe(fill)
  })

  it('explains the row of each member under a breakdown at all data', () => {
    const figure = { source: 'breakdown', name: 'channels/Wholesale' }
    const wholesale = series(billions(1, 2, 3, 4, 5, 6, 7), { key: 'channels/Wholesale', label: 'Wholesale', figure })
    const rows = builtTable(
      ['', 'FY2025', 'FY2026'],
      [
        ['Wholesale', 6, 7],
        ['Wholesale, share of total revenue', 60, 61],
      ],
    )
    renderWithClient(<Bar data={{ ...data, series: [wholesale], table: rows }} level="all_data" stacked />)

    expect(screen.getByRole('button', { name: 'Wholesale ($B)' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Explain Wholesale' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Chart range FY2022 – FY2026' })).toBeVisible()
  })

  it.each([false, true])('keeps the colour of a series when the first is off (stacked: %s)', async (stacked) => {
    const { container } = render(<Bar data={data} level="trend" stacked={stacked} />)

    await userEvent.click(screen.getByRole('button', { name: 'Cash ($B)' }))

    expect(marks(container, 'bar').map((bar) => bar.getAttribute('fill'))).toEqual([
      ...Array(4).fill('var(--color-teal)'),
      'var(--color-gain)',
    ])
  })

  it('fits the labels to the series that are on', async () => {
    const small = series(
      [1, 2, 3, 4, 5, 6, 7].map((value) => value * 1e6),
      { key: 'small', label: 'Leases' },
    )
    const { container } = render(<Bar data={{ ...data, series: [cash, small] }} level="trend" stacked={false} />)
    expect(screen.getByRole('button', { name: 'Leases ($B)' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Cash ($B)' }))

    expect(screen.getByRole('button', { name: 'Leases ($M)' })).toBeInTheDocument()
    expect(markLabels(container)).toContain('7.0')
  })

  it('leaves the axis at zero when the range holds only zeros', () => {
    const none = series([5, 5, 0, 0, 0, 0, 0], { key: 'debt', label: 'Debt' })
    const { container } = render(<Bar data={{ ...data, series: [none] }} level="trend" stacked={false} />)

    expect(marks(container, 'bar').map((bar) => bar.getAttribute('height'))).toEqual(Array(5).fill('0'))
    expect(valueAxes(container)).toEqual(['left'])
    expect(container.innerHTML).not.toMatch(/NaN|Infinity/)
  })

  it('stacks a negative amount below a visible zero line', () => {
    const repaid = series(billions(-1, -1, -1, -1, -1, -1, -1), { key: 'repaid', label: 'Repaid' })
    const { container } = render(<Bar data={{ ...data, series: [cash, repaid] }} level="trend" stacked />)

    expect(screen.getByText('Repaid ($B)')).toBeInTheDocument()
    const [first, , , , , below] = marks(container, 'bar')
    const bottom = Number(first.getAttribute('y')) + Number(first.getAttribute('height'))
    expect(Number(below.getAttribute('y'))).toBeCloseTo(bottom, 0)
    expect(container.querySelector('.recharts-reference-line')).not.toBeNull()
  })
})

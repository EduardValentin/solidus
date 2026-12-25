import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderWithClient } from '../../testing.tsx'
import { marks, markLabels, periodTicks } from '../chart/testing.ts'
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

  it('draws every period and the exact values at all data', () => {
    const { container } = render(<Bar data={data} level="all_data" stacked={false} />)

    expect(marks(container, 'bar')).toHaveLength(14)
    expect(screen.getAllByRole('columnheader')[1]).toHaveTextContent('FY2026')
    expect(screen.getByRole('row', { name: /^Cash 7400000000 8600000000/ })).toBeInTheDocument()
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { key: 'debt', label: 'Debt', unit: null, missing: 'NKE has no figure debt' })
    const { container } = render(<Bar data={{ ...data, series: [cash, missing] }} level="trend" stacked={false} />)

    expect(screen.getByText('NKE has no figure debt')).toBeInTheDocument()
    expect(marks(container, 'bar')).toHaveLength(5)
  })

  it.each([false, true])('leaves a value not reported out and says so (stacked: %s)', (stacked) => {
    const shown = { ...data, series: [cash, absent(debt, [2, 3, 4, 5, 6])] }
    const { container } = render(<Bar data={shown} level="trend" stacked={stacked} />)

    expect(marks(container, 'bar')).toHaveLength(5)
    expect(screen.getByText('Debt: not reported')).toBeInTheDocument()
  })

  it('shows the members beside a stacked breakdown', () => {
    const members = [
      { label: 'Wholesale', text: '28,058', growth_pct: 4.9, compared_with: 'FY2025' },
      { label: 'Direct', text: '18,197', growth_pct: -6.6, compared_with: 'FY2025' },
      { label: 'Other', text: '143', growth_pct: null, compared_with: null },
    ]
    const table = {
      name: 'revenue_by_channel',
      title: 'Revenue by channel',
      columns: ['', 'FY2025', 'FY2026'],
      rows: [{ figure: null, cells: ['Wholesale', '26,758', '28,058'].map((text) => ({ text, value: null, unit: null })) }],
      preview_rows: [], notes: [],
    }
    const breakdown = { ...data, members, table }
    const { rerender } = render(<Bar data={breakdown} level="trend" stacked />)

    expect(screen.getByRole('columnheader', { name: 'FY2026 (USD millions)' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'vs FY2025' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Wholesale 28,058 +4.9%' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Direct 18,197 −6.6%' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Other 143 —' })).toBeInTheDocument()

    rerender(<Bar data={breakdown} level="all_data" stacked />)
    expect(screen.getByRole('region', { name: 'Revenue by channel' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Wholesale 28,058 26,758' })).toBeInTheDocument()
    expect(screen.getByRole('rowheader', { name: 'Wholesale' })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'USD millions, %' })).toBeInTheDocument()
  })

  it('explains the row of each member under a breakdown at all data', () => {
    const figure = { source: 'breakdown', name: 'channels/Wholesale' }
    const wholesale = series(billions(1, 2, 3, 4, 5, 6, 7), { key: 'channels/Wholesale', label: 'Wholesale', figure })
    const rows = builtTable(['', 'FY2025', 'FY2026'], [
      ['Wholesale', 6, 7],
      ['Wholesale, share of total revenue', 60, 61],
    ])
    renderWithClient(<Bar data={{ ...data, series: [wholesale], table: rows }} level="all_data" stacked />)

    expect(screen.getAllByRole('button').map((each) => each.textContent)).toEqual(['ⓘExplain Wholesale'])
  })

  it('stacks a negative amount below a visible zero line', () => {
    const repaid = series(billions(-1, -1, -1, -1, -1, -1, -1), { key: 'repaid', label: 'Repaid' })
    const { container } = render(<Bar data={{ ...data, series: [cash, repaid] }} level="trend" stacked />)

    expect(screen.getByText('Repaid −$1.0B')).toBeInTheDocument()
    const [first, , , , , below] = marks(container, 'bar')
    const bottom = Number(first.getAttribute('y')) + Number(first.getAttribute('height'))
    expect(Number(below.getAttribute('y'))).toBeCloseTo(bottom, 0)
    expect(container.querySelector('.recharts-reference-line')).not.toBeNull()
  })
})

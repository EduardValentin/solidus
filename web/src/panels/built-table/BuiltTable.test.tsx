import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { explanation } from '../../explanations/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { panelData, series, table } from '../testing.ts'
import { BuiltTable } from './BuiltTable.tsx'

const YEARS = ['FY2020', 'FY2021', 'FY2022', 'FY2023', 'FY2024', 'FY2025', 'FY2026']
const NAMES = ['Revenue', 'Cost', 'Gross profit', 'SG&A', 'Interest', 'Other', 'Pretax', 'Tax', 'Net income']
const rows = NAMES.map((name) => [name, 1, 2, 3, 4, 5, 6, 7])
const statement = table(['', ...YEARS], rows, {
  notes: ['Interest is computed from lines the company reports.'],
  preview_rows: [0, 2, 8, 3],
})
const data = panelData({ type: 'built_table', title: 'Income statement', periods: [], series: [], table: statement })
const headings = () =>
  screen
    .getAllByRole('columnheader')
    .slice(1)
    .map((cell) => cell.textContent)

describe('BuiltTable', () => {
  it('charts the full history from a preview and returns focus to the row label', async () => {
    render(<BuiltTable data={data} level="trend" stacked={false} />)
    const trigger = screen.getByRole('button', { name: 'Net income' })

    await userEvent.click(trigger)

    expect(screen.getByRole('dialog', { name: 'Net income' })).toBeVisible()
    const plot = screen.getByRole('slider', { name: /Chart of Net income, FY2020 – FY2026/ })
    expect(plot).toHaveAttribute('aria-valuenow', '7')
    await userEvent.keyboard('{Escape}')
    expect(trigger).toHaveFocus()
  })

  it('draws the named rows, in their order, and the five latest periods at trend', () => {
    render(<BuiltTable data={data} level="trend" stacked={false} />)

    expect(headings()).toEqual(['FY2026', 'FY2025', 'FY2024', 'FY2023', 'FY2022'])
    expect(screen.getAllByRole('rowheader').map((each) => each.textContent)).toEqual([
      'Revenue',
      'Gross profit',
      'Net income',
      'SG&A',
    ])
    expect(screen.getByRole('row', { name: 'Revenue 7 6 5 4 3' })).toBeInTheDocument()
  })

  it('draws every period and the exact values at all data', () => {
    render(<BuiltTable data={data} level="all_data" stacked={false} />)

    expect(headings()).toEqual(YEARS.toReversed())
    expect(screen.getAllByRole('rowheader')).toHaveLength(9)
    expect(screen.getByRole('row', { name: 'Net income 7 6 5 4 3 2 1' })).toBeInTheDocument()
    expect(screen.getByText(statement.title)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText(statement.notes[0])).toBeInTheDocument()
  })

  it('names the latest quarter and its rows shortly, and keeps the full names at all data', () => {
    const quarter = table(
      ['', 'FY2027 Q1, ended 31 Aug 2026', 'FY2026 Q1, ended 31 Aug 2025'],
      [
        ['Gross margin (gross profit as a share of revenue)', 1, 2],
        ['Diluted earnings per share (US dollars)', 3, 4],
      ],
      { name: 'quarter_results', preview_rows: [0, 1] },
    )
    const { rerender } = render(<BuiltTable data={{ ...data, table: quarter }} level="trend" stacked={false} />)

    expect(headings()).toEqual(['FY2027 Q1', 'FY2026 Q1'])
    expect(screen.getByText('Quarter ended 31 Aug 2026')).toBeInTheDocument()
    expect(screen.getAllByRole('rowheader').map((each) => each.textContent)).toEqual([
      'Gross margin',
      'Diluted earnings per share ($)',
    ])

    rerender(<BuiltTable data={{ ...data, table: quarter }} level="all_data" stacked={false} />)
    expect(
      screen.getByRole('rowheader', { name: 'Gross margin (gross profit as a share of revenue)' }),
    ).toBeInTheDocument()
  })

  it('writes an insider’s role under the person’s name, so that the first column of the table is a figure', () => {
    const insiders = table(
      ['Person', 'Role', 'Shares bought on the open market'],
      [['A. Person', 'Director', 100]],
      { name: 'insider_transactions', preview_rows: [0] },
    )
    render(<BuiltTable data={{ ...data, table: insiders }} level="trend" stacked={false} />)

    expect(headings()).toEqual(['Shares bought on the open market'])
    expect(screen.getByRole('rowheader', { name: 'A. Person Director' })).toBeInTheDocument()
  })

  it.each(['trend', 'all_data'] as const)('draws a marker in the row of its figure at %s', (level) => {
    const marked = {
      ...statement,
      rows: statement.rows.map((row, place) =>
        place === 2 ? { ...row, figure: { source: 'line_item', name: 'gross_profit' } } : row,
      ),
    }
    renderWithClient(
      <BuiltTable
        data={{ ...data, table: marked }}
        level={level}
        stacked={false}
        rowMarkers={{ 'line_item:gross_profit': <span>Marked</span>, 'line_item:absent': <span>Elsewhere</span> }}
      />,
    )

    expect(screen.getByText('Marked').closest('th')).toHaveTextContent(/^Gross profit/)
    expect(screen.queryByText('Elsewhere')).toBeNull()
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { missing: 'NKE has no figure revenue' })
    render(<BuiltTable data={{ ...data, series: [missing] }} level="trend" stacked={false} />)

    expect(screen.getAllByRole('rowheader')).toHaveLength(4)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('NKE has no figure revenue')).toBeInTheDocument()
  })

  it('leaves a value not reported out and says so', () => {
    const gaps = table(['', 'FY2025', 'FY2026'], [['Interest', 'not reported', '—']], { preview_rows: [0] })
    render(<BuiltTable data={{ ...data, table: gaps }} level="trend" stacked={false} />)

    expect(screen.getByRole('row', { name: 'Interest — not reported' })).toBeInTheDocument()
  })

  it('gives every column and row a header cell', () => {
    const { container } = render(<BuiltTable data={data} level="all_data" stacked={false} />)

    expect(container.querySelectorAll('th[scope="col"]')).toHaveLength(8)
    expect(container.querySelectorAll('th[scope="row"]')).toHaveLength(9)
    expect(container.querySelectorAll('tbody td')).toHaveLength(63)
  })

  it('takes the latest periods by their heading, whatever their order', () => {
    const headed = ['Year ended 31 May 2026', '31 May 2025']
    const dated = table(['', headed[0], headed[1]], [['Revenue', 2, 1]], { preview_rows: [0] })
    render(<BuiltTable data={{ ...data, table: dated }} level="trend" stacked={false} />)

    expect(headings()).toEqual([headed[0], headed[1]])
    expect(screen.getByRole('columnheader', { name: headed[0] })).toHaveAttribute('data-latest')
    expect(screen.getByRole('columnheader', { name: headed[1] })).not.toHaveAttribute('data-latest')
  })

  it('writes a negative cell with the minus sign', () => {
    const loss = table(['', 'FY2026'], [['Free cash flow', -64]], { preview_rows: [0] })
    render(<BuiltTable data={{ ...data, table: loss }} level="trend" stacked={false} />)

    expect(screen.getByRole('row', { name: 'Free cash flow −64' })).toBeInTheDocument()
  })

  it('keeps every column when the columns are not periods', () => {
    const names = ['NKE', 'LULU', 'DECK', 'ADDYY', 'UAA', 'CROX']
    const peers = table(['', ...names], [['Margin', 1, 2, 3, 4, 5, 6]], { preview_rows: [0] })
    render(<BuiltTable data={{ ...data, table: peers }} level="trend" stacked={false} />)

    expect(headings()).toEqual(names)
  })

  describe.each(['trend', 'all_data'] as const)('at %s', (level) => {
    const figure = { source: 'line_item', name: 'revenue' }
    const draw = (name = 'income_statement') => {
      const [first, ...rest] = statement.rows
      const explained = { ...statement, name, rows: [{ ...first, figure }, ...rest] }
      renderWithClient(<BuiltTable data={{ ...data, table: explained }} level={level} stacked={false} />)
      return screen.getByRole('button', { name: 'Explain Revenue' })
    }

    it('gives each row that is a figure an explain control', () => {
      expect(draw().closest('th')).toHaveAttribute('scope', 'row')
    })

    it('gives a row that is no figure none', () => {
      draw()
      expect(screen.getAllByRole('button', { name: /^Explain / })).toHaveLength(1)
    })

    it('opens the explanation from its row', async () => {
      serve(() => explanation())
      const control = draw()

      await userEvent.click(control)

      const heading = await screen.findByRole('heading', { name: 'Return on equity' })
      expect(screen.getByRole('dialog')).toContainElement(heading)
    })

    it.each([
      ['income_statement', 'FY'],
      ['quarterly_results', 'Q'],
      ['quarter_results', 'Q'],
    ])('explains a row of %s by its %s values', async (name, periodType) => {
      const fetched = serve(() => explanation())

      await userEvent.click(draw(name))

      expect(fetched).toHaveBeenCalledExactlyOnceWith(
        expect.stringContaining(
          `/companies/NKE/figures/explain?source=line_item&name=revenue&period_type=${periodType}`,
        ),
        expect.anything(),
      )
    })
  })
})

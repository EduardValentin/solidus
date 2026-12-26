import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { explanation } from '../../features/explanations/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { absent, panelData, series, years } from '../testing.ts'
import { Table } from './Table.tsx'

const eps = series([1, 2, 3, 4, 5, 6, 7], { key: 'eps', label: 'EPS', unit: 'USD per share' })
const shares = series([11, 12, 13, 14, 15, 16, 17], { key: 'shares', label: 'Diluted shares', unit: 'shares' })
const data = panelData({ type: 'table', title: 'Per share', periods: years(7), series: [eps, shares] })
const headings = () =>
  screen
    .getAllByRole('columnheader')
    .slice(1)
    .map((cell) => cell.textContent)

describe('Table', () => {
  it('draws the five latest periods at trend', () => {
    render(<Table data={data} level="trend" stacked={false} />)

    expect(headings()).toEqual(['FY2026', 'FY2025', 'FY2024', 'FY2023', 'FY2022'])
    expect(screen.getByRole('row', { name: 'EPS (USD per share) 7 6 5 4 3' })).toBeInTheDocument()
  })

  it('draws every period and the exact values at all data', () => {
    render(<Table data={data} level="all_data" stacked={false} />)

    expect(headings()).toHaveLength(7)
    expect(screen.getByRole('region', { name: 'Per share, exact values' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'EPS (USD per share) 7 6 5 4 3 2 1' })).toBeInTheDocument()
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { key: 'shares', label: 'Diluted shares', unit: null, missing: 'NKE has no figure' })
    render(<Table data={{ ...data, series: [eps, missing] }} level="trend" stacked={false} />)

    expect(screen.getAllByRole('rowheader')).toHaveLength(1)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('NKE has no figure')).toBeInTheDocument()
  })

  it('leaves a value not reported out and says so', () => {
    render(<Table data={{ ...data, series: [absent(eps, [6])] }} level="trend" stacked={false} />)

    expect(screen.getByRole('row', { name: 'EPS not reported 6 5 4 3' })).toBeInTheDocument()
  })

  describe.each(['trend', 'all_data'] as const)('at %s', (level) => {
    const figure = { source: 'metric', name: 'eps' }
    const draw = () =>
      renderWithClient(<Table data={{ ...data, series: [{ ...eps, figure }, shares] }} level={level} stacked={false} />)

    it('gives each row that is a figure an explain control', () => {
      draw()
      expect(screen.getByRole('button', { name: 'Explain EPS' })).toBeInTheDocument()
    })

    it('draws a marker in the row of its figure', () => {
      renderWithClient(
        <Table
          data={{ ...data, series: [{ ...eps, figure }, shares] }}
          level={level}
          stacked={false}
          rowMarkers={{ 'metric:eps': <span>Marked</span>, 'metric:shares': <span>Elsewhere</span> }}
        />,
      )

      expect(screen.getByText('Marked').closest('th')).toHaveTextContent(/^EPS/)
      expect(screen.queryByText('Elsewhere')).toBeNull()
    })

    it('gives a row that is no figure none', () => {
      draw()
      expect(screen.getAllByRole('button')).toHaveLength(1)
    })

    it('opens the explanation from its row', async () => {
      serve(() => explanation())
      draw()
      const control = screen.getByRole('button', { name: 'Explain EPS' })

      await userEvent.click(control)

      const heading = await screen.findByRole('heading', { name: 'Return on equity' })
      expect(screen.getByRole('dialog')).toContainElement(heading)
    })
  })
})

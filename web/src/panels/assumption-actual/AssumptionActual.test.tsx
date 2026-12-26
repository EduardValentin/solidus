import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { marks, markLabels, periodTicks } from '../chart/testing.ts'
import { absent, panelData, series, years } from '../testing.ts'
import { AssumptionActual } from './AssumptionActual.tsx'

const margin = { label: 'Gross margin', unit: 'percent' }
const actual = series([44.8, 46, 43.5, 44.6, 42.7, 42.9, null], { ...margin, key: 'actual', role: 'actual' })
const assumed = series([null, null, null, null, null, 44.5, 45], { ...margin, key: 'assumed', role: 'assumed' })
const data = panelData({ type: 'assumption_actual', periods: years(7), series: [actual, assumed] })

describe('AssumptionActual', () => {
  it('draws the five latest periods at trend', () => {
    const { container } = render(<AssumptionActual data={data} level="trend" stacked={false} />)

    expect(periodTicks(container)).toEqual(['’22', '’23', '’24', '’25', '’26'])
    expect(marks(container, 'point')).toHaveLength(4)
    expect(marks(container, 'diamond')).toHaveLength(2)
    expect(markLabels(container)).toEqual(expect.arrayContaining(['42.9%', '45.0%']))
    expect(screen.getByText('Actual (%)')).toBeInTheDocument()
    expect(screen.getByText('Assumed (%)')).toBeInTheDocument()
  })

  it('compares the two latest years that have an actual value', () => {
    render(<AssumptionActual data={data} level="trend" stacked={false} />)

    expect(screen.getAllByRole('columnheader').map((cell) => cell.textContent)).toEqual(['%', 'FY2025', 'FY2024'])
    expect(screen.getByRole('row', { name: 'Actual 42.9 42.7' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Assumed 44.5 —' })).toBeInTheDocument()
  })

  it('draws the same range at all data, and the exact values of every period', () => {
    const { container } = render(<AssumptionActual data={data} level="all_data" stacked={false} />)

    expect(marks(container, 'point')).toHaveLength(4)
    expect(screen.getByRole('row', { name: 'Actual — 42.9 42.7 44.6 43.5 46 44.8' })).toBeInTheDocument()
    expect(screen.getAllByRole('table')).toHaveLength(1)
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { ...assumed, points: [], missing: 'NKE has no projection' })
    const { container } = render(
      <AssumptionActual data={{ ...data, series: [actual, missing] }} level="trend" stacked={false} />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('NKE has no projection')).toBeInTheDocument()
    expect(marks(container, 'point')).toHaveLength(4)
    expect(marks(container, 'diamond')).toHaveLength(0)
  })

  it('leaves a value not reported out and says so', () => {
    const { container } = render(
      <AssumptionActual data={{ ...data, series: [absent(actual, [4]), assumed] }} level="trend" stacked={false} />,
    )

    expect(marks(container, 'point')).toHaveLength(3)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('Actual: not reported in FY2024')).toBeInTheDocument()
    expect(screen.queryByText(/^Assumed: /)).toBeNull()
  })
})

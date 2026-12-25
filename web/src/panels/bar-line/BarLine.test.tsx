import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { marks, markLabels, periodTicks } from '../chart/testing.ts'
import { absent, panelData, series, years } from '../testing.ts'
import { BarLine } from './BarLine.tsx'

const revenue = series(
  [39.1, 37.4, 44.5, 46.7, 51.2, 46.3, 46.4].map((value) => value * 1e9),
  { axis: 'bar' },
)
const margin = series([44.7, 43.4, 44.8, 46, 43.5, 42.7, 42.9], {
  key: 'gross_margin_pct',
  label: 'Gross margin',
  unit: 'percent',
  axis: 'line',
})
const data = panelData({ type: 'bar_line', periods: years(7), series: [revenue, margin] })

describe('BarLine', () => {
  it('draws the five latest periods at trend', () => {
    const { container } = render(<BarLine data={data} level="trend" stacked={false} />)

    expect(periodTicks(container)).toEqual(['’22', '’23', '’24', '’25', '’26'])
    expect(marks(container, 'bar')).toHaveLength(5)
    expect(marks(container, 'point')).toHaveLength(5)
    expect(markLabels(container)).toEqual(expect.arrayContaining(['46.4', '42.9%']))
    expect(screen.getByText('Revenue ($B)')).toBeInTheDocument()
    expect(screen.getByText('Gross margin 42.9%, from 42.7% in FY2025')).toBeInTheDocument()
    expect(container.querySelectorAll('.recharts-yAxis')).toHaveLength(2)
  })

  it('draws every period and the exact values at all data', () => {
    const { container } = render(<BarLine data={data} level="all_data" stacked={false} />)

    expect(marks(container, 'bar')).toHaveLength(7)
    expect(marks(container, 'point')).toHaveLength(7)
    expect(screen.getAllByRole('columnheader')[1]).toHaveTextContent('FY2026')
    expect(screen.getByRole('row', { name: /^Gross margin \(%\) 42.9 42.7 43.5/ })).toBeInTheDocument()
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { ...margin, points: [], unit: null, missing: 'NKE has no gross margin' })
    const { container } = render(
      <BarLine data={{ ...data, series: [revenue, missing] }} level="trend" stacked={false} />,
    )

    expect(screen.getByText('NKE has no gross margin')).toBeInTheDocument()
    expect(marks(container, 'bar')).toHaveLength(5)
    expect(marks(container, 'point')).toHaveLength(0)
  })

  it('leaves a value not reported out and says so', () => {
    const { container } = render(
      <BarLine
        data={{ ...data, series: [absent(revenue, [3]), absent(margin, [6])] }}
        level="trend"
        stacked={false}
      />,
    )

    expect(marks(container, 'bar').map((bar) => bar.getAttribute('fill'))).toEqual([
      ...Array(3).fill('var(--color-series-one)'),
      'var(--color-latest-one)',
    ])
    expect(marks(container, 'point')).toHaveLength(4)
    expect(screen.getByText('Revenue: not reported in FY2023')).toBeInTheDocument()
    expect(screen.getByText('Gross margin: not reported in FY2026')).toBeInTheDocument()
    expect(screen.getByText('Gross margin (%)')).toBeInTheDocument()
  })
})

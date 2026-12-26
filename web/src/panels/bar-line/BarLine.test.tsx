import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { marks, markLabels, periodTicks, valueAxes } from '../chart/testing.ts'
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
    expect(screen.getByText('Gross margin (%)')).toBeInTheDocument()
    expect(container.querySelectorAll('.recharts-yAxis')).toHaveLength(2)
  })

  it('puts no label but the latest period’s on a bar', () => {
    const { container } = render(<BarLine data={data} level="trend" stacked={false} />)

    const onBars = [...container.querySelectorAll('rect.fill-surface + [data-mark-label]')]
    expect(onBars).not.toHaveLength(0)
    expect(onBars.filter((label) => !label.classList.contains('font-semibold'))).toEqual([])
    expect(markLabels(container)).toEqual(expect.arrayContaining(['46.4', '42.9%']))
  })

  it('draws the same range at all data, and the exact values of every period', () => {
    const { container } = render(<BarLine data={data} level="all_data" stacked={false} />)

    expect(marks(container, 'bar')).toHaveLength(5)
    expect(marks(container, 'point')).toHaveLength(5)
    expect(screen.getAllByRole('columnheader')[1]).toHaveTextContent('FY2026')
    expect(screen.getByRole('row', { name: /^Gross margin \(%\) 42.9 42.7 43.5/ })).toBeInTheDocument()
  })

  it('moves the line to the left axis, in its own colour, when the bars are off', async () => {
    const { container } = render(<BarLine data={data} level="trend" stacked={false} />)
    expect(valueAxes(container)).toEqual(['left', 'right'])

    await userEvent.click(screen.getByRole('button', { name: 'Revenue ($B)' }))

    expect(valueAxes(container)).toEqual(['left'])
    expect(marks(container, 'bar')).toHaveLength(0)
    expect(marks(container, 'point').map((point) => point.getAttribute('fill'))).toEqual(
      Array(5).fill('var(--color-teal)'),
    )
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { ...margin, points: [], unit: null, missing: 'NKE has no gross margin' })
    const { container } = render(
      <BarLine data={{ ...data, series: [revenue, missing] }} level="trend" stacked={false} />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('NKE has no gross margin')).toBeInTheDocument()
    expect(marks(container, 'bar')).toHaveLength(5)
    expect(marks(container, 'point')).toHaveLength(0)
  })

  it('leaves a value not reported out and says so', () => {
    const { container } = render(
      <BarLine data={{ ...data, series: [absent(revenue, [3]), absent(margin, [6])] }} level="trend" stacked={false} />,
    )

    expect(marks(container, 'bar').map((bar) => bar.getAttribute('fill'))).toEqual([
      ...Array(3).fill('var(--color-series)'),
      'var(--color-accent)',
    ])
    expect(marks(container, 'point')).toHaveLength(4)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('Revenue: not reported in FY2023')).toBeInTheDocument()
    expect(screen.getByText('Gross margin: not reported in FY2026')).toBeInTheDocument()
    expect(screen.getByText('Gross margin (%)')).toBeInTheDocument()
  })
})

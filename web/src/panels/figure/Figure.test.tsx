import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { marks, markLabels, periodTicks } from '../chart/testing.ts'
import { absent, panelData, series, years } from '../testing.ts'
import { Figure } from './Figure.tsx'

const billions = (...values: number[]) => values.map((value) => value * 1e9)
const fcf = series(billions(3.8, 4.2, 4.5, 8.3, 9.9, 8.6, 7.4), { key: 'fcf', label: 'Free cash flow' })
const data = panelData({ type: 'figure', title: 'Free cash flow', periods: years(7), series: [fcf] })

describe('Figure', () => {
  it('draws the five latest periods at trend', () => {
    const { container } = render(<Figure data={data} level="trend" stacked={false} />)

    expect(periodTicks(container)).toEqual(['’22', '’23', '’24', '’25', '’26'])
    expect(marks(container, 'bar')).toHaveLength(5)
    expect(markLabels(container)).toEqual(expect.arrayContaining(['7.4', '4.5']))
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('draws the same range at all data, and the exact values of every period', () => {
    const { container } = render(<Figure data={data} level="all_data" stacked={false} />)

    expect(marks(container, 'bar')).toHaveLength(5)
    expect(screen.getByRole('row', { name: /^Free cash flow 7400000000 8600000000/ })).toBeInTheDocument()
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { key: 'fcf', label: 'Free cash flow', unit: null, missing: 'NKE has no figure fcf' })
    const { container } = render(<Figure data={{ ...data, series: [missing] }} level="trend" stacked={false} />)

    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('NKE has no figure fcf')).toBeInTheDocument()
    expect(marks(container, 'bar')).toHaveLength(0)
  })

  it('leaves a value not reported out and says so', () => {
    const { container } = render(
      <Figure data={{ ...data, series: [absent(fcf, [6])] }} level="trend" stacked={false} />,
    )

    expect(marks(container, 'bar')).toHaveLength(4)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('Free cash flow: not reported in FY2026')).toBeInTheDocument()
  })
})

import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { marks, markLabels, periodTicks } from '../chart/testing.ts'
import { absent, panelData, series, years } from '../testing.ts'
import { Line } from './Line.tsx'

const roic = series([18, 19, 20, 21, 22, 23, 24], { key: 'roic', label: 'ROIC', unit: 'percent' })
const roe = series([31, 32, 33, 34, 35, 36, 37], { key: 'roe', label: 'ROE', unit: 'percent' })
const data = panelData({ title: 'Returns', periods: years(7), series: [roic, roe] })

describe('Line', () => {
  it('draws the five latest periods at trend', () => {
    const { container } = render(<Line data={data} level="trend" stacked={false} />)

    expect(periodTicks(container)).toEqual(['’22', '’23', '’24', '’25', '’26'])
    expect(marks(container, 'point')).toHaveLength(10)
    expect(markLabels(container)).toEqual(expect.arrayContaining(['24.0%', '37.0%']))
    expect(screen.getByText('ROIC (%)')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /Returns, FY2022 to FY2026.*All data/ })).toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('draws every period and the exact values at all data', () => {
    const { container } = render(<Line data={data} level="all_data" stacked={false} />)

    expect(marks(container, 'point')).toHaveLength(14)
    expect(screen.getAllByRole('columnheader').map((cell) => cell.textContent)).toEqual(
      ['%', 'FY2026', 'FY2025', 'FY2024', 'FY2023', 'FY2022', 'FY2021', 'FY2020'],
    )
    expect(screen.getByRole('row', { name: /ROIC 24 23 22 21 20 19 18/ })).toBeInTheDocument()
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { key: 'roe', label: 'ROE', unit: null, missing: 'NKE has no figure roe' })
    const { container } = render(<Line data={{ ...data, series: [roic, missing] }} level="trend" stacked={false} />)

    expect(screen.getByText('NKE has no figure roe')).toBeInTheDocument()
    expect(marks(container, 'point')).toHaveLength(5)
  })

  it('leaves a value not reported out and says so', () => {
    const gap = absent(roic, [4])
    const { container } = render(<Line data={{ ...data, series: [gap] }} level="trend" stacked={false} />)

    expect(marks(container, 'point')).toHaveLength(4)
    expect(container.querySelector('.recharts-line-curve')!.getAttribute('d')!.match(/M/g)).toHaveLength(2)
    expect(screen.getByText('ROIC: not reported in FY2024')).toBeInTheDocument()
  })

  it('draws two units on two axes', () => {
    const eps = series([1, 2, 3, 4, 5, 6, 7], { key: 'eps', label: 'EPS', unit: 'USD per share' })
    const { container } = render(<Line data={{ ...data, series: [roic, eps] }} level="trend" stacked={false} />)

    expect(container.querySelectorAll('.recharts-yAxis')).toHaveLength(2)
    expect(screen.getByText('EPS ($)')).toBeInTheDocument()
  })
})

import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { marks, markLabels, periodTicks, valueAxes } from '../chart/testing.ts'
import { absent, panelData, quarters, series, years } from '../testing.ts'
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
    expect(screen.getByRole('slider', { name: 'Chart of Returns, FY2022 – FY2026' })).toBeInTheDocument()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('draws the same range at all data, and the exact values of every period', () => {
    const { container } = render(<Line data={data} level="all_data" stacked={false} />)

    expect(marks(container, 'point')).toHaveLength(10)
    expect(screen.getAllByRole('columnheader').map((cell) => cell.textContent)).toEqual([
      '%',
      'FY2026',
      'FY2025',
      'FY2024',
      'FY2023',
      'FY2022',
      'FY2021',
      'FY2020',
    ])
    expect(screen.getByRole('row', { name: /ROIC 24 23 22 21 20 19 18/ })).toBeInTheDocument()
  })

  it('names a missing series and draws the rest', () => {
    const missing = series([], { key: 'roe', label: 'ROE', unit: null, missing: 'NKE has no figure roe' })
    const { container } = render(<Line data={{ ...data, series: [roic, missing] }} level="trend" stacked={false} />)

    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('NKE has no figure roe')).toBeInTheDocument()
    expect(marks(container, 'point')).toHaveLength(5)
  })

  it('leaves a value not reported out and says so', () => {
    const gap = absent(roic, [4])
    const { container } = render(<Line data={{ ...data, series: [gap] }} level="trend" stacked={false} />)

    expect(marks(container, 'point')).toHaveLength(4)
    expect(container.querySelector('.recharts-line-curve')!.getAttribute('d')!.match(/M/g)).toHaveLength(2)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('ROIC: not reported in FY2024')).toBeInTheDocument()
  })

  it('draws two units on two axes', () => {
    const eps = series([1, 2, 3, 4, 5, 6, 7], { key: 'eps', label: 'EPS', unit: 'USD per share' })
    const { container } = render(<Line data={{ ...data, series: [roic, eps] }} level="trend" stacked={false} />)

    expect(container.querySelectorAll('.recharts-yAxis')).toHaveLength(2)
    expect(screen.getByText('EPS ($)')).toBeInTheDocument()
  })

  it('draws the latest twenty of forty quarters', () => {
    const values = Array.from({ length: 40 }, (_, index) => index + 1)
    const quarterly = { ...data, period_type: 'Q', periods: quarters(40), series: [{ ...roic, ...series(values) }] }
    const { container } = render(<Line data={quarterly} level="trend" stacked={false} />)

    expect(marks(container, 'point')).toHaveLength(20)
  })

  it('keeps the colour of a series and gives a lone axis the left side when the first is off', async () => {
    const eps = series([1, 2, 3, 4, 5, 6, 7], { key: 'eps', label: 'EPS', unit: 'USD per share' })
    const { container } = render(<Line data={{ ...data, series: [roic, eps] }} level="trend" stacked={false} />)
    const colours = () => new Set(marks(container, 'point').map((point) => point.getAttribute('fill')))

    await userEvent.click(screen.getByRole('button', { name: 'ROIC (%)' }))

    expect(colours()).toEqual(new Set(['var(--color-gain)']))
    expect(valueAxes(container)).toEqual(['left'])
  })

  it('keeps the axes and says what is missing when the range holds no value', () => {
    const old = absent(roic, [2, 3, 4, 5, 6])
    const { container } = render(<Line data={{ ...data, series: [old] }} level="trend" stacked={false} />)

    expect(periodTicks(container)).toHaveLength(5)
    expect(valueAxes(container)).toEqual(['left'])
    expect(container.innerHTML).not.toMatch(/NaN|Infinity/)
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('ROIC: not reported')).toBeInTheDocument()
  })

  it('says nothing about the gaps of a series that is off', async () => {
    render(<Line data={{ ...data, series: [absent(roic, [4]), roe] }} level="trend" stacked={false} />)

    await userEvent.click(screen.getByRole('button', { name: 'ROIC (%)' }))

    expect(screen.queryByRole('button', { name: 'Notes' })).toBeNull()
  })
})

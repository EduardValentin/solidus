import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { Line } from '../line/Line.tsx'
import { panelData, series } from '../testing.ts'

const roic = series([1, 2, 3], { key: 'roic', label: 'ROIC', unit: 'percent' })
const roe = series([4, 5, 6], { key: 'roe', label: 'ROE', unit: 'percent' })
const draw = (drawn = [roic, roe], changes = {}) =>
  render(<Line data={panelData({ series: drawn, ...changes })} level="trend" stacked={false} />)
const entry = (name: string) => screen.getByRole('button', { name })
const showAll = () => screen.queryByRole('button', { name: 'Show all' })

describe('Legend', () => {
  it('turns a series off and on by keyboard', async () => {
    draw()
    expect(entry('ROIC (%)')).toHaveAttribute('aria-pressed', 'true')

    entry('ROIC (%)').focus()
    await userEvent.keyboard('{Enter}')
    expect(entry('ROIC (%)')).toHaveAttribute('aria-pressed', 'false')
    expect(entry('ROIC (%)')).toHaveFocus()

    await userEvent.keyboard(' ')
    expect(entry('ROIC (%)')).toHaveAttribute('aria-pressed', 'true')
  })

  it('keeps the last series on, and its button in reach', async () => {
    draw()
    await userEvent.click(entry('ROIC (%)'))
    expect(entry('ROE (%)')).toHaveAttribute('aria-disabled', 'true')
    expect(entry('ROIC (%)')).not.toHaveAttribute('aria-disabled')

    await userEvent.click(entry('ROE (%)'))

    expect(entry('ROE (%)')).toHaveAttribute('aria-pressed', 'true')
    expect(entry('ROE (%)')).toHaveFocus()
  })

  it('gives a lone series the same button', () => {
    draw([roic])
    expect(entry('ROIC (%)')).toHaveAttribute('aria-disabled', 'true')
  })

  it('offers all series only while one is off, then hands the focus to the first', async () => {
    draw()
    expect(showAll()).toBeNull()
    await userEvent.click(entry('ROE (%)'))

    await userEvent.click(showAll()!)

    expect(showAll()).toBeNull()
    expect(entry('ROE (%)')).toHaveAttribute('aria-pressed', 'true')
    expect(entry('ROIC (%)')).toHaveFocus()
  })

  it('remembers a series that is off after the chart was away, for its own frequency only', async () => {
    const { unmount } = draw()
    await userEvent.click(entry('ROE (%)'))
    unmount()

    const quarterly = draw([roic, roe], { period_type: 'Q' })
    expect(entry('ROE (%)')).toHaveAttribute('aria-pressed', 'true')
    quarterly.unmount()

    draw()
    expect(entry('ROE (%)')).toHaveAttribute('aria-pressed', 'false')
  })

  it('has no button for a series that never has a value', () => {
    draw([roic, { ...series([null, null, null]), key: 'roe', label: 'ROE' }])

    expect(screen.queryByRole('button', { name: /ROE/ })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('ROE: —')).toBeInTheDocument()
  })
})

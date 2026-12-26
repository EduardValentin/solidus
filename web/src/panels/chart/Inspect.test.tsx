import { act, fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { BarLine } from '../bar-line/BarLine.tsx'
import { absent, panelData, series, years } from '../testing.ts'

const revenue = series(
  [1, 2, 44_538, 46_309, 46_398].map((millions) => millions * 1e6),
  {
    points: ['1', '2', '44,538', '46,309', '46,398'].map((text, index) => ({
      value: [1, 2, 44_538, 46_309, 46_398][index] * 1e6,
      status: 'resolved',
      text,
    })),
  },
)
const margin = absent(
  series([10, 11, 12, 13, 14], { key: 'margin', label: 'Operating margin', unit: 'percent', axis: 'line' }),
  [2],
)
const data = panelData({ type: 'bar_line', periods: years(5), series: [revenue, margin] })

const PLOT = { left: 100, width: 500 }
const middleOf = (period: number) => PLOT.left + (period + 0.5) * (PLOT.width / 5)

function draw() {
  const { container } = render(<BarLine data={data} level="trend" stacked={false} />)
  const plot = screen.getByRole('slider', { name: 'Chart of Revenue, FY2022 – FY2026' })
  container.querySelector('[data-plot-area]')!.getBoundingClientRect = () => PLOT as DOMRect
  const tip = () => container.querySelector('[data-exact-values]')
  return { container, plot, tip }
}

const mouse = { pointerId: 1, pointerType: 'mouse', isPrimary: true, clientY: 50 }
const touch = { ...mouse, pointerType: 'touch' }

describe('Inspect', () => {
  it('speaks the latest period, and shows it when the plot takes the focus by keyboard', async () => {
    const { plot, tip } = draw()

    expect(plot).toHaveAttribute('aria-valuetext', 'FY2026: Revenue 46,398 USD millions; Operating margin 14')
    expect(plot).toHaveAttribute('aria-valuemin', '1')
    expect(plot).toHaveAttribute('aria-valuemax', '5')
    expect(plot).toHaveAttribute('aria-valuenow', '5')
    expect(tip()).toBeNull()

    act(() => plot.focus())
    expect(tip()).toHaveTextContent('FY2026')
    expect(tip()).toHaveTextContent('46,398 USD millions')
    expect(tip()).toHaveAttribute('aria-hidden', 'true')
  })

  it('moves by arrows, Home and End, and stops at the ends', async () => {
    const { plot } = draw()
    act(() => plot.focus())

    const reached = async (key: string) => {
      await userEvent.keyboard(`{${key}}`)
      return plot.getAttribute('aria-valuenow')
    }
    expect(await reached('ArrowRight')).toBe('5')
    expect(await reached('ArrowLeft')).toBe('4')
    expect(await reached('ArrowDown')).toBe('3')
    expect(plot).toHaveAttribute('aria-valuetext', 'FY2024: Revenue 44,538 USD millions; Operating margin not reported')
    expect(await reached('ArrowUp')).toBe('4')
    expect(await reached('Home')).toBe('1')
    expect(await reached('ArrowLeft')).toBe('1')
    expect(await reached('End')).toBe('5')
  })

  it('hides on Escape, which it keeps from what is around it only while something shows', () => {
    const { plot, tip } = draw()
    act(() => plot.focus())

    expect(fireEvent.keyDown(plot, { key: 'Escape' })).toBe(false)
    expect(tip()).toBeNull()
    expect(fireEvent.keyDown(plot, { key: 'Escape' })).toBe(true)
  })

  it('leaves key combinations to the browser', () => {
    const { plot } = draw()

    expect(fireEvent.keyDown(plot, { key: 'ArrowLeft', altKey: true })).toBe(true)
    expect(plot).toHaveAttribute('aria-valuenow', '5')
  })

  it('shows the period under the mouse and hides when the mouse leaves', () => {
    const { plot, tip, container } = draw()

    fireEvent.pointerMove(plot, { ...mouse, clientX: middleOf(1) })
    expect(tip()).toHaveTextContent('FY2023')
    expect(container.querySelector('[data-inspected]')).not.toBeNull()
    fireEvent.pointerMove(plot, { ...mouse, clientX: PLOT.left + PLOT.width + 40 })
    expect(tip()).toHaveTextContent('FY2026')

    fireEvent.pointerLeave(plot, mouse)
    expect(tip()).toBeNull()
  })

  it('shows a tapped period, and nothing for a moving finger', () => {
    const { plot, tip } = draw()

    fireEvent.pointerMove(plot, { ...touch, clientX: middleOf(1) })
    expect(tip()).toBeNull()

    fireEvent.pointerDown(plot, { ...touch, clientX: middleOf(1) })
    fireEvent.pointerUp(plot, { ...touch, clientX: middleOf(1) + 4 })
    fireEvent.click(plot, { clientX: middleOf(1) + 4, clientY: 50 })
    expect(tip()).toHaveTextContent('FY2023')
  })

  it('leaves no values behind after a drag', () => {
    const { plot, tip } = draw()
    fireEvent.pointerMove(plot, { ...mouse, clientX: middleOf(1) })

    fireEvent.pointerDown(plot, { ...mouse, clientX: middleOf(1) })
    fireEvent.pointerMove(plot, { ...mouse, buttons: 1, clientX: middleOf(1) + 60 })
    expect(tip()).toBeNull()
    fireEvent.pointerUp(plot, { ...mouse, clientX: middleOf(1) + 60 })
    fireEvent.click(plot, { clientX: middleOf(1) + 60, clientY: 50 })
    expect(tip()).toBeNull()
  })

  it('names only the series that are on', async () => {
    const { plot } = draw()

    await userEvent.click(screen.getByRole('button', { name: /^Revenue/ }))

    expect(plot).toHaveAttribute('aria-valuetext', 'FY2026: Operating margin 14')
  })

  it('starts again at the latest period when the range changes', async () => {
    const { plot } = draw()
    act(() => plot.focus())
    await userEvent.keyboard('{Home}')

    await userEvent.click(screen.getByRole('button', { name: /^Chart range/ }))
    await userEvent.click(screen.getByRole('radio', { name: '3Y' }))
    await userEvent.click(screen.getByRole('button', { name: 'Apply range' }))

    expect(plot).toHaveAttribute('aria-valuenow', '3')
    expect(plot).toHaveAttribute('aria-valuemax', '3')
    expect(plot).toHaveAccessibleName('Chart of Revenue, FY2024 – FY2026')
  })
})

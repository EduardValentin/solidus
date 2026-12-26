import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { Line } from '../line/Line.tsx'
import { panelData, quarters, series, years } from '../testing.ts'
import { periodTicks } from './testing.ts'

function history(periods: ReturnType<typeof years>, periodType = 'FY') {
  const values = periods.map((_, index) => index + 1)
  return panelData({ periods, period_type: periodType, series: [series(values)] })
}

const draw = (data: ReturnType<typeof history>) => render(<Line data={data} level="trend" stacked={false} />)

const rangeButton = () => screen.getByRole('button', { name: /^Chart range / })

async function open() {
  await userEvent.click(rangeButton())
  return screen.getByRole('dialog', { name: 'Chart range' })
}

const choices = (dialog: HTMLElement) =>
  within(within(dialog).getByRole('group', { name: 'Latest' }))
    .getAllByRole('radio')
    .map((button) => button.parentElement!.textContent)

const from = (dialog: HTMLElement) => within(dialog).getByRole('combobox', { name: 'From' })
const to = (dialog: HTMLElement) => within(dialog).getByRole('combobox', { name: 'To' })

describe('RangeControl', () => {
  it('names the range in force on a button under the plot', () => {
    draw(history(years(12)))

    expect(rangeButton()).toHaveAccessibleName('Chart range FY2022 – FY2026')
    expect(rangeButton()).toHaveTextContent('FY2022 – FY2026')
    expect(rangeButton()).toHaveAttribute('aria-haspopup', 'dialog')
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it.each([
    [3, ['1Y', '3Y', 'All']],
    [5, ['1Y', '3Y', '5Y', 'All']],
    [12, ['1Y', '3Y', '5Y', '10Y', 'All']],
  ])('offers the latest years that a history of %i years covers', async (count, offered) => {
    draw(history(years(count)))

    expect(choices(await open())).toEqual(offered)
  })

  it.each([
    [8, ['1Y', 'All']],
    [40, ['1Y', '3Y', '5Y', '10Y', 'All']],
  ])('counts a year as four of %i quarters', async (count, offered) => {
    draw(history(quarters(count), 'Q'))

    expect(choices(await open())).toEqual(offered)
  })

  it('stages the preset and commits the new dates only on Apply range', async () => {
    const { container } = draw(history(years(12)))

    const dialog = await open()
    expect(within(dialog).getByRole('radio', { name: '5Y' })).toBeChecked()
    await userEvent.click(within(dialog).getByRole('radio', { name: '3Y' }))
    expect(from(dialog)).toHaveDisplayValue('FY2024')
    expect(to(dialog)).toHaveDisplayValue('FY2026')
    expect(periodTicks(container)).toEqual(['’22', '’23', '’24', '’25', '’26'])
    await userEvent.click(screen.getByRole('button', { name: 'Apply range' }))

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(periodTicks(container)).toEqual(['’24', '’25', '’26'])
    expect(rangeButton()).toHaveAccessibleName('Chart range FY2024 – FY2026')
    expect(rangeButton()).toHaveFocus()
  })

  it('keeps the two ends in order and applies them', async () => {
    const { container } = draw(history(years(12)))

    const dialog = await open()
    expect(from(dialog)).toHaveDisplayValue('FY2022')
    expect(to(dialog)).toHaveDisplayValue('FY2026')

    await userEvent.selectOptions(to(dialog), 'FY2018')
    expect(from(dialog)).toHaveDisplayValue('FY2018')
    await userEvent.selectOptions(from(dialog), 'FY2020')
    expect(to(dialog)).toHaveDisplayValue('FY2020')
    await userEvent.selectOptions(to(dialog), 'FY2021')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Apply range' }))

    expect(periodTicks(container)).toEqual(['’20', '’21'])
    expect(rangeButton()).toHaveFocus()
  })

  it('shows one period when both ends are it', async () => {
    const { container } = draw(history(years(12)))

    const dialog = await open()
    await userEvent.selectOptions(from(dialog), 'FY2026')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Apply range' }))

    expect(periodTicks(container)).toEqual(['’26'])
    expect(rangeButton()).toHaveAccessibleName('Chart range FY2026')
  })

  it.each([
    ['Cancel', (dialog: HTMLElement) => userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }))],
    ['Escape', () => userEvent.keyboard('{Escape}')],
  ])('keeps the range and returns the focus on %s', async (_, leave) => {
    draw(history(years(12)))

    const dialog = await open()
    await userEvent.selectOptions(from(dialog), 'FY2016')
    await leave(dialog)

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(rangeButton()).toHaveAccessibleName('Chart range FY2022 – FY2026')
    expect(rangeButton()).toHaveFocus()
    expect(from(await open())).toHaveDisplayValue('FY2022')
  })

  it('puts the focus on the range button even when the dialog was opened without it', async () => {
    draw(history(years(12)))

    fireEvent.click(rangeButton())
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(rangeButton()).toHaveFocus()
  })

  it('keeps a range of its own for annual and for quarterly values', async () => {
    const annual = history(years(12))
    const quarterly = history(quarters(40), 'Q')
    const { rerender } = draw(annual)

    await userEvent.click(within(await open()).getByRole('radio', { name: '3Y' }))
    await userEvent.click(screen.getByRole('button', { name: 'Apply range' }))
    rerender(<Line data={quarterly} level="trend" stacked={false} />)
    expect(rangeButton()).toHaveAccessibleName('Chart range FY2022 Q1 – FY2026 Q4')
    await userEvent.click(within(await open()).getByRole('radio', { name: '1Y' }))
    await userEvent.click(screen.getByRole('button', { name: 'Apply range' }))
    rerender(<Line data={annual} level="trend" stacked={false} />)

    expect(rangeButton()).toHaveAccessibleName('Chart range FY2024 – FY2026')
    rerender(<Line data={quarterly} level="trend" stacked={false} />)
    expect(rangeButton()).toHaveAccessibleName('Chart range FY2026 Q1 – FY2026 Q4')
  })
})

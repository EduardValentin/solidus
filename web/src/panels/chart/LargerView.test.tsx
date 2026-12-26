import { fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { Level } from '../../api/panels.ts'
import { renderWithClient } from '../../testing.tsx'
import { PanelFrame } from '../frame/PanelFrame.tsx'
import { panel, panelData, series, years } from '../testing.ts'

const values = Array.from({ length: 12 }, (_, index) => index + 1)
const history = panelData({
  periods: years(12),
  series: [series(values), series(values, { key: 'cost', label: 'Cost' })],
  headline: null,
})

function draw({ type = 'line', level = 'trend' as Level, data = history } = {}) {
  const onLevel = vi.fn()
  renderWithClient(
    <PanelFrame
      ticker="NKE"
      panel={panel({ type })}
      level={level}
      data={{ ...data, type }}
      error={null}
      onRetry={vi.fn()}
      onLevel={onLevel}
    />,
  )
  return { onLevel }
}

const opener = () => screen.getByRole('button', { name: 'Larger view of Revenue' })

async function open() {
  await userEvent.click(opener())
  return screen.getByRole('dialog', { name: 'Revenue' })
}

describe('the larger view', () => {
  it.each([
    ['line', 'trend', true],
    ['figure', 'all_data', true],
    ['line', 'glance', false],
    ['table', 'trend', false],
  ] as const)('is offered for a %s panel at %s: %s', (type, level, offered) => {
    draw({ type, level })

    expect(screen.queryAllByRole('button', { name: 'Larger view of Revenue' })).toHaveLength(offered ? 1 : 0)
  })

  it('is not offered when there is no value to draw', () => {
    draw({ data: { ...history, series: [series(values.map(() => null))] } })

    expect(screen.queryByRole('button', { name: 'Larger view of Revenue' })).toBeNull()
  })

  it('holds the chart and its controls, with no table and no detail slider', async () => {
    draw({ level: 'all_data' })
    const dialog = within(await open())

    expect(dialog.getByRole('slider')).toHaveAccessibleName('Chart of Revenue, FY2022 – FY2026')
    expect(dialog.getByRole('button', { name: 'Chart range FY2022 – FY2026' })).toBeInTheDocument()
    expect(dialog.queryByRole('table')).toBeNull()
  })

  it('shares series and range with the page, and gives the focus back', async () => {
    draw()
    const dialog = await open()

    await userEvent.click(within(dialog).getByRole('button', { name: /^Cost/ }))
    await userEvent.click(within(dialog).getByRole('button', { name: /^Chart range/ }))
    await userEvent.click(screen.getByRole('radio', { name: '3Y' }))
    await userEvent.click(screen.getByRole('button', { name: 'Apply range' }))
    expect(dialog).toBeVisible()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }))

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(opener()).toHaveFocus()
    expect(screen.getByRole('button', { name: /^Cost/ })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('button', { name: 'Chart range FY2024 – FY2026' })).toBeInTheDocument()
  })

  it('stays open when the range dialog inside it closes', async () => {
    draw()
    const dialog = await open()
    await userEvent.click(within(dialog).getByRole('button', { name: /^Chart range/ }))
    screen.getByRole('dialog', { name: 'Chart range' })

    await userEvent.keyboard('{Escape}')

    expect(screen.getByRole('dialog', { name: 'Revenue' })).toBeInTheDocument()
  })

  it('does not change the level when its plot is dragged', async () => {
    const { onLevel } = draw()
    const plot = within(await open()).getByRole('slider')
    const from = { pointerId: 1, isPrimary: true, button: 0, clientX: 100, clientY: 100 }

    fireEvent.pointerDown(plot, from)
    fireEvent.pointerUp(plot, { ...from, clientX: 200 })

    expect(onLevel).not.toHaveBeenCalled()
  })
})

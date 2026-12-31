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
  renderWithClient(
    <PanelFrame
      ticker="NKE"
      panel={panel({ type })}
      level={level}
      data={{ ...data, type }}
      error={null}
      onRetry={vi.fn()}
    />,
  )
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
    expect(dialog.queryByRole('table')).toBeNull()
  })

  it('shares series and range with the page, and gives the focus back', async () => {
    draw()
    const dialog = await open()

    await userEvent.click(within(dialog).getByRole('button', { name: /^Cost/ }))
    fireEvent.keyDown(within(dialog).getByRole('slider'), { key: '+' })
    expect(dialog).toBeVisible()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }))

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(opener()).toHaveFocus()
    expect(screen.getByRole('button', { name: /^Cost/ })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('slider', { name: /FY2024 – FY2026/ })).toBeInTheDocument()
  })

  it('keeps the table in the current full-screen session', async () => {
    draw()
    expect(screen.queryByRole('button', { name: 'Data table' })).toBeNull()
    const dialog = within(await open())
    await userEvent.click(dialog.getByRole('button', { name: 'Data table' }))
    expect(dialog.getByRole('table')).toBeVisible()
    await userEvent.click(dialog.getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('table')).toBeNull()
    expect(within(await open()).queryByRole('table')).toBeNull()
  })
})

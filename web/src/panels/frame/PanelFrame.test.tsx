import { act, fireEvent, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentProps } from 'react'
import { describe, expect, it, vi } from 'vitest'

import type { Panel } from '../../api/panels.ts'
import { explanation } from '../../features/explanations/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { chartViewKey, chooseRange, forgetChartViews } from '../chart/chartViews.ts'
import { panel, panelData, series, table, years } from '../testing.ts'
import { PanelFrame } from './PanelFrame.tsx'

function draw(changes: Partial<ComponentProps<typeof PanelFrame>> = {}) {
  const props: ComponentProps<typeof PanelFrame> = {
    ticker: 'NKE',
    panel: panel(),
    level: 'glance',
    data: panelData(),
    error: null,
    onRetry: vi.fn(),
    onLevel: vi.fn(),
    ...changes,
  }
  return { ...renderWithClient(<PanelFrame {...props} />), props }
}

describe('PanelFrame', () => {
  it('draws the title, the controls slot and the periods under an id other pages link to', () => {
    const { container } = draw({ controls: <button type="button">Extra</button> })

    expect(screen.getByRole('region', { name: 'Revenue' })).toBe(container.querySelector('#panel-7'))
    expect(screen.getByRole('button', { name: 'Extra' })).toBeInTheDocument()
    expect(screen.getByText('FY2024 – FY2026')).toBeInTheDocument()
  })

  it('names the periods the level draws in a panel with no chart', () => {
    const fiscalYears = [2020, 2021, 2022, 2023, 2024, 2025, 2026]
    const periods = fiscalYears.map((year) => ({
      fiscal_year: year,
      fiscal_quarter: null,
      period_end: null,
      label: `FY${year}`,
      after_transition: null,
    }))
    const data = panelData({ periods })
    const table = panel({ type: 'table' })

    const { unmount } = draw({ panel: table, data, level: 'glance' })
    expect(screen.getByText('FY2022 – FY2026')).toBeInTheDocument()
    unmount()

    draw({ panel: table, data, level: 'all_data' })
    expect(screen.getByText('FY2020 – FY2026')).toBeInTheDocument()
  })

  it.each([
    ['line', 'trend', 'FY', 'Annual'],
    ['bar', 'all_data', 'FY', 'Annual'],
    ['figure', 'trend', 'Q', 'Quarterly'],
  ] as const)('says of a %s chart at %s whether its values are by year or quarter', (type, level, periodType, word) => {
    draw({ panel: panel({ type }), level, data: panelData({ type, period_type: periodType }) })

    expect(screen.getByText(word)).toBeInTheDocument()
  })

  it('names the periods of a chart at glance', () => {
    draw({ level: 'glance' })

    expect(screen.getByText('FY2024 – FY2026')).toBeInTheDocument()
    expect(screen.queryByText('Annual')).toBeNull()
  })

  it('shows loading', () => {
    draw({ data: undefined })

    expect(screen.getByRole('heading', { name: 'Revenue' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Loading')
  })

  it('shows a failure with a retry button', async () => {
    const { props } = draw({ data: undefined, error: new Error('the service answered 500; try again') })

    expect(screen.getByRole('alert')).toHaveTextContent('Failed to load')
    expect(screen.getByRole('alert')).toHaveTextContent('the service answered 500; try again')
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(props.onRetry).toHaveBeenCalledOnce()
  })

  it('shows the reason a panel is not available', () => {
    draw({
      data: panelData({
        unavailable: 'not available for this company',
        headline: null,
        series: [series([], { missing: 'NKE reports no stores' })],
      }),
    })

    expect(screen.getByText('Not available for this company')).toBeInTheDocument()
    expect(screen.getByText('NKE reports no stores')).toBeInTheDocument()
  })

  it('shows the sentence of a panel that cannot be built, and of a broken one', () => {
    draw({ data: panelData({ unavailable: 'NKE has no stored quarter' }) })
    expect(screen.getByText('NKE has no stored quarter')).toBeInTheDocument()

    draw({ panel: panel({ id: 8, broken: 'the series names no figure' }), data: undefined })
    expect(screen.getByText('the series names no figure')).toBeInTheDocument()
  })

  it('has an explain control beside its title at every level', () => {
    for (const level of ['glance', 'trend', 'all_data'] as const) {
      const { container, unmount } = draw({ level })
      const control = screen.getByRole('button', { name: 'Explain Revenue' })

      expect(screen.getByRole('heading', { name: 'Revenue' }).compareDocumentPosition(control)).toBe(
        Node.DOCUMENT_POSITION_FOLLOWING,
      )
      expect(control.compareDocumentPosition(container.querySelector('[data-chart]')!)).toBe(
        Node.DOCUMENT_POSITION_FOLLOWING,
      )
      unmount()
    }
  })

  it('keeps the explain control while loading, after a failure and when broken', () => {
    const states = [
      { data: undefined },
      { data: undefined, error: new Error('no answer') },
      { data: undefined, panel: panel({ broken: 'the series names no figure' } as Partial<Panel>) },
    ]
    for (const state of states) {
      const { unmount } = draw(state)
      expect(screen.getByText('Explain Revenue')).toBeInTheDocument()
      unmount()
    }
  })

  it('explains the figure of a figure panel directly', async () => {
    const fetched = serve(() => explanation())
    const figure = { source: 'metric', name: 'roe_pct' }
    draw({ panel: panel({ type: 'figure' }), data: panelData({ type: 'figure', series: [series([1], { figure })] }) })

    await userEvent.click(screen.getByText('Explain Revenue'))

    expect(await screen.findByRole('heading', { name: 'Return on equity' })).toBeInTheDocument()
    expect(fetched).toHaveBeenCalledExactlyOnceWith(
      expect.stringContaining('/companies/NKE/figures/explain?source=metric&name=roe_pct&period_type=FY'),
      expect.anything(),
    )
  })

  it('says when there is nothing to show', () => {
    draw({ data: panelData({ periods: [], series: [], headline: null }) })

    expect(screen.getByText('Nothing to show')).toBeInTheDocument()
  })

  it('says why a built table is empty, in the notes of the service', () => {
    const empty = table(['', 'FY2026'], [], { notes: ['The latest annual report has no income statement.'] })
    draw({ data: panelData({ periods: [], series: [], headline: null, table: empty }) })

    expect(screen.getByText('The latest annual report has no income statement.')).toBeInTheDocument()
  })

  it('says which gap affects the years it draws, and follows the range', () => {
    const gap_notes = [{ text: 'Debt repaid: mismatch in FY2016.', fiscal_years: [2016], kind: 'line_item' as const }]
    const data = panelData({ periods: years(11), gap: gap_notes[0]!.text, gap_notes })
    draw({ level: 'trend', data })
    expect(screen.queryByText(/Debt repaid/)).toBeNull()

    act(() => chooseRange(chartViewKey(data), 'all'))

    expect(screen.getByText('Debt repaid: mismatch in FY2016.')).toBeInTheDocument()
    forgetChartViews()
  })

  it('holds the level slider and says when a level was not saved', () => {
    draw({ level: 'trend', saveError: 'The level was not saved: try again' })

    expect(screen.getByRole('slider', { name: 'Revenue detail' })).toHaveAttribute('aria-valuetext', 'Trend')
    expect(screen.getByRole('alert')).toHaveTextContent('The level was not saved: try again')
  })

  it('moves a level when its chart is dragged', () => {
    const { container, props } = draw()
    const from = { pointerId: 1, isPrimary: true, button: 0, clientX: 100, clientY: 100 }

    fireEvent.pointerDown(container.querySelector('[data-chart]')!, from)
    fireEvent.pointerUp(container.querySelector('[data-chart]')!, { ...from, clientX: 160 })

    expect(props.onLevel).toHaveBeenCalledExactlyOnceWith('trend')
  })
})

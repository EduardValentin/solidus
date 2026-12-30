import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentProps } from 'react'
import { describe, expect, it, vi } from 'vitest'

import type { Panel } from '../../api/panels.ts'
import { explanation } from '../../explanations/testing.ts'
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
  it('opens the compact detail and controls without changing the saved level', async () => {
    const onSelect = vi.fn()
    const { container, props } = draw({ actions: [{ label: 'Extra', onSelect }] })
    expect(screen.getByRole('region', { name: 'Revenue' })).toBe(container.querySelector('#panel-7'))
    await userEvent.click(screen.getByRole('button', { name: /Revenue/ }))
    expect(screen.getByRole('button', { name: 'Extra' })).toBeInTheDocument()
    expect(screen.getByRole('slider', { name: /FY2024 – FY2026/ })).toBeVisible()
    expect(props.onLevel).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Extra' }))
    expect(onSelect).toHaveBeenCalledOnce()
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('keeps loading and retry inside an open headline detail', async () => {
    const { props, rerender, client } = draw()
    const update = (error: Error | null) => rerender(
      <QueryClientProvider client={client}>
        <PanelFrame {...props} data={undefined} error={error} />
      </QueryClientProvider>,
    )
    await userEvent.click(screen.getByRole('button', { name: /Revenue/ }))
    const detail = within(screen.getByRole('dialog'))

    update(null)
    expect(detail.getByRole('status')).toHaveTextContent('Loading')

    update(new Error('Offline'))
    await userEvent.click(detail.getByRole('button', { name: 'Try again' }))
    expect(props.onRetry).toHaveBeenCalledOnce()
  })

  it('puts dates on the range and the actual basis on mixed panels', () => {
    draw({ level: 'trend', mark: 'Annual' })
    expect(screen.getByRole('slider', { name: /FY2024 – FY2026/ })).toBeVisible()
    expect(screen.getByText('Annual')).toBeVisible()
  })

  it('keeps the last known value and affected period in the notes of a missing stat', async () => {
    draw({
      data: panelData({
        headline: { ...panelData().headline!, value: null, last_known: { value: 40, period: 'FY2024' } },
      }),
    })
    expect(screen.queryByText(/Last known/)).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: /Data gaps/ }))
    expect(screen.getByRole('dialog')).toHaveTextContent('No FY2026 figure. Last known: $40 in FY2024.')
  })

  it('combines table notes, unavailable series and gaps in a single panel dialog', () => {
    draw({
      panel: panel({ type: 'built_table' }),
      level: 'trend',
      data: panelData({
        type: 'built_table',
        table: table(['', 'FY2026'], [['Revenue', 32]], { notes: ['Includes royalties.'] }),
        series: [series([], { missing: 'No quarterly figure' })],
        gap_notes: [{ kind: 'line_item', text: 'No source in FY2026.', fiscal_years: [2026] }],
      }),
    })
    expect(screen.queryByRole('button', { name: 'Notes' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Data gaps' }))
    const dialog = screen.getByRole('dialog', { name: 'Revenue · Data gaps' })
    expect(dialog).toHaveTextContent('Includes royalties.')
    expect(dialog).toHaveTextContent('No quarterly figure')
    expect(dialog).toHaveTextContent('No source in FY2026.')
  })

  it('shows loading', () => {
    draw({ data: undefined })

    expect(screen.getByRole('region', { name: 'Revenue' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Revenue actions' })).toBeNull()
    expect(screen.getByRole('status')).toHaveTextContent('Loading')
  })

  it('shows a failure with a retry button', async () => {
    const { props } = draw({ data: undefined, error: new Error('the service answered 500; try again') })

    expect(screen.getByRole('alert')).toHaveTextContent('The panel could not be read')
    expect(screen.getByRole('alert')).toHaveTextContent('the service answered 500; try again')
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(props.onRetry).toHaveBeenCalledOnce()
    expect(screen.getByRole('region', { name: 'Revenue' })).toHaveFocus()
  })

  it('opens an unavailable panel from the one short cue in the headline strip', async () => {
    draw({
      data: panelData({
        unavailable: 'not available for this company',
        headline: null,
        series: [series([], { missing: 'NKE reports no stores' })],
      }),
    })

    expect(screen.queryByText('Not available for this company')).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Revenue Data gaps' }))
    expect(screen.getByText('Not available for this company')).toBeInTheDocument()
    expect(screen.getByText('NKE reports no stores')).toBeInTheDocument()
  })

  it('shows the sentence of a panel that cannot be built, and of a broken one', () => {
    draw({ level: 'trend', data: panelData({ unavailable: 'NKE has no stored quarter' }) })
    expect(screen.getByText('NKE has no stored quarter')).toBeInTheDocument()

    draw({ level: 'trend', panel: panel({ id: 8, broken: 'the series names no figure' }), data: undefined })
    expect(screen.getByText('the series names no figure')).toBeInTheDocument()
  })

  it.each(['glance', 'trend', 'all_data'] as const)('has an explain action at %s', async (level) => {
    draw({ level })
    await userEvent.click(screen.getByRole('button', { name: level === 'glance' ? /^Revenue / : 'Revenue actions' }))
    expect(screen.getByRole('button', { name: 'Explain' })).toBeVisible()
  })

  it('keeps the explain control while loading, after a failure and when broken', async () => {
    const states = [
      { data: undefined },
      { data: undefined, error: new Error('no answer') },
      { data: undefined, panel: panel({ broken: 'the series names no figure' } as Partial<Panel>) },
    ]
    for (const state of states) {
      const { unmount } = draw({ ...state, level: 'trend' })
      await userEvent.click(screen.getByRole('button', { name: 'Revenue actions' }))
      expect(screen.getByRole('button', { name: 'Explain' })).toBeInTheDocument()
      unmount()
    }
  })

  it('explains the figure of a figure panel directly', async () => {
    const fetched = serve(() => explanation())
    const figure = { source: 'metric', name: 'roe_pct' }
    draw({ panel: panel({ type: 'figure' }), data: panelData({ type: 'figure', series: [series([1], { figure })] }) })

    await userEvent.click(screen.getByRole('button', { name: /^Revenue / }))
    await userEvent.click(screen.getByRole('button', { name: 'Explain' }))

    expect(await screen.findByRole('heading', { name: 'Return on equity' })).toBeInTheDocument()
    expect(fetched).toHaveBeenCalledExactlyOnceWith(
      expect.stringContaining('/companies/NKE/figures/explain?source=metric&name=roe_pct&period_type=FY'),
      expect.anything(),
    )
  })

  it('says when there is nothing to show', () => {
    draw({ level: 'trend', data: panelData({ periods: [], series: [], headline: null }) })

    expect(screen.getByText('Nothing to show')).toBeInTheDocument()
  })

  it('says why a built table is empty, in the notes of the service', () => {
    const empty = table(['', 'FY2026'], [], { notes: ['The latest annual report has no income statement.'] })
    draw({ level: 'trend', data: panelData({ periods: [], series: [], headline: null, table: empty }) })

    fireEvent.click(screen.getByRole('button', { name: 'Notes' }))
    expect(screen.getByText('The latest annual report has no income statement.')).toBeInTheDocument()
  })

  it('says which gap affects the years it draws, and follows the range', async () => {
    const gap_notes = [{ text: 'Debt repaid: mismatch in FY2016.', fiscal_years: [2016], kind: 'line_item' as const }]
    const data = panelData({ periods: years(11), gap: gap_notes[0]!.text, gap_notes })
    draw({ level: 'trend', data })
    expect(screen.queryByText(/Debt repaid/)).toBeNull()

    act(() => chooseRange(chartViewKey(data), 'all'))

    await userEvent.click(screen.getByRole('button', { name: 'Data gaps' }))
    expect(screen.getByText('Debt repaid: mismatch in FY2016.')).toBeInTheDocument()
    forgetChartViews()
  })

  it('shows the selected level in the menu and reports a failed save', async () => {
    draw({ level: 'trend', saveError: 'The level was not saved: try again' })

    await userEvent.click(screen.getByRole('button', { name: 'Revenue actions' }))
    expect(screen.getByRole('radio', { name: 'Trend' })).toBeChecked()
    expect(screen.getByRole('alert')).toHaveTextContent('The level was not saved: try again')
  })

  it.each(['{Enter}', ' '])('moves through the levels with the arrows and takes one with %j', async (key) => {
    const { props } = draw({ level: 'trend' })
    await userEvent.click(screen.getByRole('button', { name: 'Revenue actions' }))
    act(() => screen.getByRole('radio', { name: 'Trend' }).focus())

    await userEvent.keyboard('{ArrowRight}')
    await userEvent.keyboard('{ArrowLeft}{ArrowLeft}')

    expect(screen.getByRole('radio', { name: 'Glance' })).toBeChecked()
    expect(props.onLevel).not.toHaveBeenCalled()

    await userEvent.keyboard(key)

    expect(props.onLevel).toHaveBeenCalledExactlyOnceWith('glance')
    await vi.waitFor(() => expect(screen.queryByRole('radio')).toBeNull())
  })

  it('takes a level with one click, and closes on the current one without saving', async () => {
    const { props } = draw({ level: 'trend' })
    const open = () => userEvent.click(screen.getByRole('button', { name: 'Revenue actions' }))

    await open()
    await userEvent.click(screen.getByRole('radio', { name: 'Trend' }))
    await vi.waitFor(() => expect(screen.queryByRole('radio')).toBeNull())
    expect(props.onLevel).not.toHaveBeenCalled()

    await open()
    await userEvent.click(screen.getByRole('radio', { name: 'All data' }))
    expect(props.onLevel).toHaveBeenCalledExactlyOnceWith('all_data')
  })

  it('leaves the chosen level alone when its chart is dragged', () => {
    const { container, props } = draw({ level: 'trend' })
    const from = { pointerId: 1, isPrimary: true, button: 0, clientX: 100, clientY: 100 }

    fireEvent.pointerDown(container.querySelector('[data-chart]')!, from)
    fireEvent.pointerUp(container.querySelector('[data-chart]')!, { ...from, clientX: 160 })

    expect(props.onLevel).not.toHaveBeenCalled()
  })
})

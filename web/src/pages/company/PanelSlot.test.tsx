import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { Panel, PanelData } from '../../api/panels.ts'
import type { ResearchItem } from '../../api/research.ts'
import { explanation } from '../../features/explanations/testing.ts'
import { judgmentLookup } from '../../features/research/judgmentLookup.ts'
import { judgment, kinds } from '../../features/research/testing.ts'
import { run } from '../../features/runs/testing.ts'
import { panel, panelData, series } from '../../panels/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { PanelSlot } from './PanelSlot.tsx'

const EPS = { source: 'line_item', name: 'eps' }
const described = {
  key: 'eps',
  label: 'EPS',
  figure: { ...EPS, period_type: 'FY' },
  formula: null,
  inputs: {},
  axis: null,
  role: null,
}
const eps = series([1, 2, 3], { key: 'eps', label: 'EPS', figure: EPS })

const table = (changes: Partial<Panel> = {}) =>
  panel({ type: 'table', title: 'Per share', series: [described], ...changes } as Partial<Panel>)

function draw(shown: Panel, items: ResearchItem[] = [], data: Partial<PanelData> = {}) {
  const onRunStarted = vi.fn()
  const fetched = serve((method, url) => {
    if (method === 'POST') return run({ id: 9, status: 'queued' })
    if (url.includes('/run-kinds')) return kinds
    if (url.includes('/runs')) return { runs: [], more: 0 }
    if (url.includes('/explain')) return explanation()
    return panelData({ type: shown.type, title: shown.title, series: [eps], ...data })
  })
  renderWithClient(
    <MemoryRouter>
      <PanelSlot
        ticker="NKE"
        panel={shown}
        level={shown.level}
        onLevel={vi.fn()}
        periodType="FY"
        amongQuarters={false}
        judgments={judgmentLookup(items, [shown])}
        onRunStarted={onRunStarted}
      />
    </MemoryRouter>,
  )
  const targets = () =>
    fetched.mock.calls
      .filter(([, init]) => init?.method === 'POST')
      .map(([, init]) => JSON.parse(String(init!.body)).request.target)
  return { onRunStarted, targets }
}

const start = async () => {
  await waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(2))
  await userEvent.click(screen.getByRole('button', { name: 'Start' }))
}

describe('PanelSlot', () => {
  it('shows a frame marker', async () => {
    draw(table(), [judgment('panel:7', { level: 'watch', title: 'Per share' })])

    expect(await screen.findByRole('button', { name: 'Watch judgment of Per share' })).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: 'Per share actions' }))
    expect(screen.getByRole('button', { name: 'Judge again' })).toBeVisible()
  })

  it('hands row markers to a table panel', async () => {
    draw(table(), [judgment('line:line_item:eps', { title: 'EPS', shown_with: null })])

    const row = await screen.findByRole('row', { name: /^EPS/ })
    expect(within(row).getByRole('button', { name: 'Fine judgment of EPS' })).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: 'Per share actions' }))
    expect(screen.getByRole('button', { name: 'Judge this' })).toBeVisible()
  })

  it('shows only the frame markers at glance', async () => {
    draw(table({ level: 'glance' }), [
      judgment('panel:7', { title: 'Per share' }),
      judgment('line:line_item:eps', { title: 'EPS', shown_with: null }),
    ])

    expect(await screen.findByRole('button', { name: 'Fine judgment of Per share' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Fine judgment of EPS' })).toBeNull()
  })

  it('shows once, in its footer, the period its judgments rest on when they need renewal', async () => {
    draw(table(), [
      judgment('panel:7', { title: 'Per share', needs_renewal: true, rests_on: 'FY2025' }),
      judgment('line:line_item:eps', { title: 'EPS', needs_renewal: true, rests_on: 'FY2024' }),
    ])

    const row = await screen.findByRole('row', { name: /^EPS/ })
    expect(within(row).getByText('Needs renewal · rests on FY2024')).toBeVisible()
    expect(screen.getByText('Needs renewal · rests on FY2025')).toBeVisible()
  })

  it('judges the panel and names the run it started', async () => {
    const { onRunStarted, targets } = draw(table())

    await userEvent.click(screen.getByRole('button', { name: 'Per share actions' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Judge this' }))
    await start()

    await waitFor(() => expect(onRunStarted).toHaveBeenCalledWith(expect.objectContaining({ id: 9 })))
    expect(targets()).toEqual(['panel:7'])
  })

  it.each([
    ['a table', table(), 'line:line_item:eps', EPS],
    [
      'the exact values of a chart',
      panel({ level: 'all_data', series: table().series } as Partial<Panel>),
      'line:line_item:eps',
      EPS,
    ],
    ['a KPI', table(), 'kpi:stores', { source: 'kpi', name: 'stores' }],
  ])('judges a row of %s from the part its explanation opens', async (_, shown, target, figure) => {
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        disconnect() {}
      },
    )
    const { targets } = draw(shown, [], { series: [{ ...eps, figure }] })

    const control = await screen.findByRole('button', { name: 'Explain EPS' })
    await userEvent.click(control)
    const opened = screen.getByRole('dialog', { name: 'EPS' })
    await userEvent.click(within(opened).getByRole('button', { name: 'Judge this' }))
    expect(screen.getByRole('dialog', { name: 'Judge this' })).toHaveTextContent('Judges EPS from')
    await start()

    await waitFor(() => expect(targets()).toEqual([target]))
  })

  it('offers to judge a row again where it has a judgment', async () => {
    draw(table(), [judgment('line:line_item:eps', { title: 'EPS', shown_with: null })])

    const control = await screen.findByRole('button', { name: 'Explain EPS' })
    await userEvent.click(control)

    const opened = screen.getByRole('dialog', { name: 'EPS' })
    expect(within(opened).getByRole('button', { name: 'Judge again' })).toBeVisible()
  })

  it('offers to judge a withheld judgment again, for the panel and for a row', async () => {
    const withheld = { state: 'has_findings', findings_count: 1 } as const
    draw(table(), [judgment('panel:7', withheld), judgment('line:line_item:eps', withheld)])

    const control = await screen.findByRole('button', { name: 'Explain EPS' })
    await userEvent.click(control)

    const opened = screen.getByRole('dialog', { name: 'EPS' })
    expect(within(opened).getByRole('button', { name: 'Judge again' })).toBeVisible()
    await userEvent.keyboard('{Escape}')
    await userEvent.click(screen.getByRole('button', { name: 'Per share actions' }))
    expect(await screen.findByRole('button', { name: 'Judge again' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Judge this' })).not.toBeInTheDocument()
  })

  it('keeps the explanation of a row open when Escape closes the dialog over it', async () => {
    draw(table())
    await userEvent.click(await screen.findByRole('button', { name: 'Explain EPS' }))
    const opened = screen.getByRole('dialog', { name: 'EPS' })
    await userEvent.click(within(opened).getByRole('button', { name: 'Judge this' }))
    screen.getByRole('spinbutton').focus()

    await userEvent.keyboard('{Escape}')

    expect(opened).toBeVisible()
  })
})

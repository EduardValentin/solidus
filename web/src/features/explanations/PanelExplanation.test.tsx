import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import type { Panel, PanelData } from '../../api/panels.ts'
import { panel, panelData, series } from '../../panels/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { PanelExplanation } from './PanelExplanation.tsx'
import { explanation, term } from './testing.ts'

type Described = Extract<Panel, { broken: null }>['series'][number]

const described = (changes: Partial<Described>): Described => ({
  key: 'roe',
  label: null,
  figure: null,
  formula: null,
  inputs: {},
  unit: null,
  transform: null,
  period_type: null,
  axis: null,
  role: null,
  ...changes,
})

const ROE = { source: 'metric', name: 'roe_pct' }
const roe = series([1, 2, 3], { key: 'roe', label: 'Return on equity', unit: 'percent', figure: ROE })
const button = (name: string) => screen.getByRole('button', { name })

function open(description: Panel, data?: PanelData, entries = [term()]) {
  const fetched = serve((_, url) =>
    url.includes('/explanations') ? { kind: 'panel_type', entries, more: 0 } : explanation(),
  )
  renderWithClient(<PanelExplanation ticker="NKE" panel={description} data={data} />)
  return () => fetched.mock.calls.map(([url]) => url).filter((url) => url.includes('/figures/explain'))
}

describe('PanelExplanation', () => {
  it("lists the series and shows the chosen figure's explanation", async () => {
    const asked = open(panel({ series: [described({ figure: ROE })] }), panelData({ series: [roe] }))
    expect(await screen.findByText('A value over time.')).toBeInTheDocument()
    expect(button('Return on equity')).toHaveAttribute('aria-expanded', 'false')
    expect(asked()).toEqual([])

    await userEvent.click(button('Return on equity'))

    expect(button('Return on equity')).toHaveAttribute('aria-expanded', 'true')
    expect(await screen.findByText('Profit earned on the money the owners have in the company.')).toBeInTheDocument()
    expect(asked()).toEqual([expect.stringContaining('source=metric&name=roe_pct&period_type=FY')])
  })

  it('shows a formula series as its text and inputs', async () => {
    const capex = { source: 'line_item', name: 'capex' }
    const share = described({ key: 'share', formula: 'capex / cfo', inputs: { capex, cfo: { ...capex, name: 'cfo' } } })
    const asked = open(
      panel({ series: [share] }),
      panelData({ series: [series([1], { key: 'share', label: 'Reinvested' })] }),
    )
    await userEvent.click(button('Reinvested'))

    const item = screen.getByText('capex / cfo').closest('li')!
    expect(within(item).getByRole('button', { name: 'cfo' })).toBeInTheDocument()
    expect(asked()).toEqual([])

    await userEvent.click(button('capex'))

    expect(await screen.findByRole('heading', { name: 'Return on equity' })).toBeInTheDocument()
    expect(asked()).toEqual([expect.stringContaining('source=line_item&name=capex&period_type=FY')])
  })

  it('asks for the period of the values shown, and for the own period of a series described with one', async () => {
    const quarterly = series([1], { key: 'margin', label: 'Margin', figure: { source: 'metric', name: 'margin' } })
    const asked = open(
      panel({ series: [described({ figure: ROE, period_type: 'FY' }), described({ key: 'margin' })] }),
      panelData({ period_type: 'Q', series: [roe, quarterly] }),
    )

    await userEvent.click(button('Return on equity'))
    await userEvent.click(button('Margin'))

    expect(asked()).toEqual([expect.stringContaining('period_type=FY'), expect.stringContaining('period_type=Q')])
  })

  it('finds the description of each member of a described breakdown', async () => {
    const every = described({ key: 'segments', figure: { source: 'breakdown', name: 'segments/*' }, period_type: 'FY' })
    const member = { source: 'breakdown', name: 'segments/Converse' }
    const drawn = series([1], { key: 'segments/Converse', label: 'Converse', figure: member })
    const asked = open(panel({ series: [every] }), panelData({ period_type: 'Q', series: [drawn] }))

    await userEvent.click(button('Converse'))

    expect(asked()).toEqual([expect.stringContaining('name=segments%2FConverse&period_type=FY')])
  })

  it('tells an assumed series from the actual one of the same name', () => {
    const drawn = [series([1], { role: 'actual' }), series([1], { key: 'assumed', role: 'assumed' })]
    open(panel(), panelData({ series: drawn }))

    expect(button('Revenue (actual)')).toBeInTheDocument()
    expect(button('Revenue (assumed)')).toBeInTheDocument()
  })

  it("shows the type's entry alone without data and for a broken panel, or says there is none", async () => {
    open(panel())
    expect(await screen.findByText('A value over time.')).toBeInTheDocument()
    expect(screen.queryByRole('button')).toBeNull()

    open(panel({ type: 'pie', broken: 'the type is unknown' } as Partial<Panel>), panelData())
    expect(await screen.findByText('There is no explanation of this yet.')).toBeInTheDocument()
    expect(screen.queryByRole('button')).toBeNull()
  })
})

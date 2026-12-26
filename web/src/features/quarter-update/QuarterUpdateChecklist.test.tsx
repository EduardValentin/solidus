import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState, type ComponentProps } from 'react'
import { describe, expect, it, vi } from 'vitest'

import type { QuarterUpdate } from '../../api/quarterUpdate.ts'
import type { Run } from '../../api/runs.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { judgment, startedWith } from '../research/testing.ts'
import { run } from '../runs/testing.ts'
import { QuarterUpdateChecklist } from './QuarterUpdateChecklist.tsx'
import { QuarterUpdateOffer } from './QuarterUpdateOffer.tsx'
import { quarterUpdate } from './testing.ts'

const started = run({ id: 9, kind: 'quarter_update', status: 'queued' })

function OfferAndChecklist(handlers: Pick<ComponentProps<typeof QuarterUpdateChecklist>, 'onStarted' | 'onClose'>) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <QuarterUpdateOffer ticker="NKE" open={open} onToggle={() => setOpen(!open)} />
      {open && <QuarterUpdateChecklist ticker="NKE" {...handlers} />}
    </>
  )
}

async function open({ preview = quarterUpdate(), start = (): unknown => started }: { preview?: QuarterUpdate; start?: () => unknown } = {}) {
  let active: Run[] = []
  const fetched = serve((method, url) => {
    if (url.includes('/figures/resolve')) {
      return { points: [{ fiscal_year: 2027, fiscal_quarter: 1, period_end: '2026-08-31' }] }
    }
    if (method === 'POST') return start()
    if (url.endsWith('/quarter-update')) return preview
    if (url.includes('/run-kinds')) return { kinds: [{ kind: 'quarter_update', default_budget_usd: 5 }], budget_limit_usd: 50 }
    if (url.includes('/research?')) {
      return { latest: null, items: [judgment('panel:1', { title: '1' }), judgment()], more: 0 }
    }
    if (url.includes('/layout')) return { panels: [{ id: 1, title: 'Revenue', series: [], broken: null }], hidden: [] }
    return { runs: active, more: 0 }
  })
  const onStarted = vi.fn()
  const onClose = vi.fn()
  const { client } = renderWithClient(<OfferAndChecklist onStarted={onStarted} onClose={onClose} />)
  await userEvent.click(await screen.findByRole('button', { name: 'Update for FY2027Q1' }))
  await screen.findByRole('form', { name: 'Update for FY2027Q1' })
  const works = (runs: Run[]) => {
    active = runs
    return act(() => client.invalidateQueries({ queryKey: ['runs', 'active'] }))
  }
  return { fetched, onStarted, onClose, works }
}

const box = (name: string | RegExp) => screen.getByRole('checkbox', { name })

describe('QuarterUpdateChecklist', () => {
  it('checks every selectable item', async () => {
    await open()

    const sections = within(screen.getByRole('group', { name: 'Sections' }))
    const judgments = within(screen.getByRole('group', { name: 'Judgments' }))
    expect(await judgments.findByRole('checkbox', { name: 'Revenue' })).toBeChecked()
    expect(screen.getAllByRole('checkbox')).toHaveLength(5)
    for (const each of screen.getAllByRole('checkbox')) expect(each).toBeChecked()
    expect(sections.getByRole('checkbox', { name: 'Earnings call FY2027 Q1' })).toHaveAccessibleDescription('Not written')
    expect(sections.getByRole('checkbox', { name: 'Earnings trends' })).toHaveAccessibleDescription(
      'Needs renewal · rests on FY2026 Q4',
    )
    expect(judgments.getByRole('checkbox', { name: 'Revenue' })).toHaveAccessibleDescription(
      'Needs renewal · rests on FY2026 Q3',
    )
  })

  it('names the fiscal quarter of an item that rests on a date', async () => {
    const dated = { target: 'panel:1', title: '1', rests_on: '2026-08-31', selected: true }
    await open({ preview: quarterUpdate({ judgments: [dated] }) })

    await waitFor(() =>
      expect(
        within(screen.getByRole('group', { name: 'Judgments' })).getByRole('checkbox'),
      ).toHaveAccessibleDescription('Needs renewal · rests on FY2027 Q1'),
    )
  })

  it('leaves an unchecked judgment out of the request', async () => {
    const { fetched, onStarted } = await open()

    await userEvent.click(box('Balance sheet'))
    await userEvent.click(screen.getByRole('button', { name: 'Start the update' }))
    const dialog = screen.getByRole('dialog', { name: 'Update for FY2027Q1' })
    expect(dialog).toHaveTextContent(
      'The service refreshes NKE, reads the KPIs it can by rule, and starts agents only for what is checked.',
    )
    await waitFor(() => expect(within(dialog).getByRole('spinbutton')).toHaveValue(5))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Start' }))

    await waitFor(() => expect(onStarted).toHaveBeenCalledWith(started))
    expect(startedWith(fetched)).toEqual([
      ['/api/runs', {
        kind: 'quarter_update',
        company: 'NKE',
        request: { sections: ['calls/FY2027Q1', 'call_trends'], judgments: ['panel:1'], kpis: true },
        budget_usd: 5,
      }],
    ])
  })

  it('shows the waiting KPIs and the annual report note', async () => {
    await open()

    expect(box('Read the 2 KPIs that wait')).toHaveAccessibleDescription('Stores opened, Digital share of sales')
    expect(screen.getByText(/3 items wait for a research run/)).toBeVisible()
    expect(screen.getByText('Budget: $5.00, estimated')).toBeVisible()
  })

  it('leaves out what the preview does not hold', async () => {
    await open({
      preview: quarterUpdate({ sections: [], kpis_waiting: [], annual_report_items: 0, annual_report_note: null }),
    })

    expect(screen.queryByRole('group', { name: 'Sections' })).toBeNull()
    expect(screen.queryByRole('checkbox', { name: /KPI/ })).toBeNull()
    expect(screen.queryByText(/annual report/)).toBeNull()
  })

  it('works by keyboard alone', async () => {
    const { fetched, onClose } = await open()
    const user = userEvent.setup()
    expect(screen.getByRole('heading', { level: 2, name: 'Update for FY2027Q1' })).toHaveFocus()

    await user.tab()
    expect(box('Earnings call FY2027 Q1')).toHaveFocus()
    await user.tab()
    await user.keyboard(' ')
    expect(box('Earnings trends')).not.toBeChecked()
    for (let presses = 0; presses < 5; presses++) await user.tab()
    expect(screen.getByRole('button', { name: 'Start the update' })).toHaveFocus()
    await user.keyboard('{Enter}')
    expect(screen.getByRole('dialog', { name: 'Update for FY2027Q1' })).toBeVisible()
    act(() => screen.getByRole('button', { name: 'Close' }).focus())
    await user.keyboard('{Enter}')
    expect(screen.queryByRole('dialog')).toBeNull()

    act(() => screen.getByRole('button', { name: 'Start the update' }).focus())
    await user.tab({ shift: true })
    await user.keyboard('{Enter}')
    expect(onClose).toHaveBeenCalledOnce()
    expect(startedWith(fetched)).toEqual([])
  })

  it('shows why the service refuses the start', async () => {
    const reason = 'call_trends needs calls/FY2027Q1, which is not written; select it too'
    const { onStarted } = await open({
      start: () => Response.json({ error: 'refused', reasons: [reason] }, { status: 422 }),
    })

    await userEvent.click(box('Earnings call FY2027 Q1'))
    await userEvent.click(screen.getByRole('button', { name: 'Start the update' }))
    await waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(5))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    expect(await screen.findByText(reason)).toBeVisible()
    expect(onStarted).not.toHaveBeenCalled()
  })

  it('is hidden while a run works and comes back with the same choice', async () => {
    const { works } = await open()
    await userEvent.click(box('Balance sheet'))

    await works([run()])
    await waitFor(() => expect(screen.queryByRole('form')).toBeNull())
    await works([])

    expect(await screen.findByRole('checkbox', { name: 'Balance sheet' })).not.toBeChecked()
  })
})

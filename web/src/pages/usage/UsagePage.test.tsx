import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { ALPHA, BETA, usageReport, usageRun, usageTotal } from './testing.tsx'
import { UsagePage } from './UsagePage.tsx'

function open(answer: (url: string) => unknown, address = '/usage') {
  const fetched = serve((_method, url) => (url.startsWith('/api/usage') ? answer(url) : []))
  renderWithClient(
    <MemoryRouter initialEntries={[address]}>
      <UsagePage />
    </MemoryRouter>,
  )
  return fetched
}

const table = (name: RegExp) => screen.findByRole('table', { name })

const rowsOf = (element: HTMLElement) =>
  within(element)
    .getAllByRole('row')
    .slice(1)
    .map((row) => within(row).queryAllByRole('cell').concat(within(row).queryAllByRole('rowheader')))
    .map((cells) => cells.map((cell) => cell.textContent))

describe('UsagePage', () => {
  it('shows the totals and the runs the service gave', async () => {
    const all = usageTotal({ runs: 7, estimated_usd: 1234.5 })
    open(() => usageReport({ totals: { ...usageReport().totals, all } }))

    const models = await table(/^Tokens per model/)
    expect(within(models).getByRole('rowheader', { name: 'alpha-model' })).toBeVisible()
    expect(within(models).getByRole('cell', { name: '32,400' })).toBeVisible()
    expect(within(models).getByRole('cell', { name: '50,000' })).toBeVisible()
    expect(screen.getByText('$1,234.50')).toBeVisible()
    expect(screen.getByText('7')).toBeVisible()
    expect(within(await table(/^Per company/)).getByRole('rowheader', { name: /NKE/ })).toBeVisible()
    expect(within(await table(/^Per kind of work/)).getByRole('rowheader', { name: /Data collector/ })).toBeVisible()

    const runs = await table(/^Runs/)
    expect(within(runs).getByRole('rowheader', { name: /NKE/ })).toBeVisible()
    expect(within(runs).getByRole('cell', { name: 'Data collector' })).toBeVisible()
    expect(within(runs).getByRole('cell', { name: /25 Dec 2026/ })).toBeVisible()
    expect(within(runs).getByRole('cell', { name: '$6.50' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Show older runs' })).not.toBeInTheDocument()
  })

  it('leaves out the totals per company when one is chosen', async () => {
    const fetched = open(() => usageReport({ company: 'NKE' }), '/usage?company=nke')

    expect(await table(/^Per kind of work/)).toBeVisible()
    expect(screen.queryByRole('table', { name: /^Per company/ })).not.toBeInTheDocument()
    expect(fetched).toHaveBeenCalledWith('/api/usage?limit=50&offset=0&company=NKE', { method: 'GET' })
  })

  it('says once that the prices are estimates', async () => {
    open(() => usageReport())

    await table(/^Runs/)

    expect(screen.getAllByText('Estimated at API list prices; the subscription is not charged per run')).toHaveLength(1)
  })

  it('puts the estimated price right after the name in every table, where it is not scrolled away', async () => {
    open(() => usageReport())

    for (const name of [/^Per company/, /^Per kind of work/, /^Runs/]) {
      const headings = within(await table(name)).getAllByRole('columnheader')
      expect(headings[1]).toHaveTextContent('Estimated price')
    }
    expect(rowsOf(await table(/^Runs/))[0]).toContain('$6.50')
  })

  it('keeps a run with two models in one row and shows the tokens of each on request', async () => {
    open(() => usageReport({ runs: [usageRun({ usage: [ALPHA, BETA] })] }))
    const user = userEvent.setup()

    const runs = await table(/^Runs/)
    expect(rowsOf(runs)).toHaveLength(1)
    await user.click(within(runs).getByRole('button', { name: 'Tokens of run 1, NKE' }))

    const dialog = within(screen.getByRole('dialog', { name: 'Tokens of run 1, NKE' }))
    expect(dialog.getByRole('heading', { name: 'beta-model' })).toBeVisible()
    expect(dialog.getByText('32,400')).toBeVisible()
    expect(dialog.getByText('15,000')).toBeVisible()
  })

  it('offers no tokens for a run that used nothing', async () => {
    open(() => usageReport({ runs: [usageRun({ usage: [], estimated_usd: 0 })] }))

    const runs = await table(/^Runs/)

    expect(within(runs).queryByRole('button', { name: /Tokens/ })).not.toBeInTheDocument()
    expect(within(runs).getByRole('cell', { name: '$0.00' })).toBeVisible()
  })

  it('marks a run that reached its budget and links it to its run', async () => {
    open(() => usageReport({ runs: [usageRun({ status: 'budget_reached', status_label: 'budget reached' })] }))

    const runs = within(await table(/^Runs/))

    expect(runs.getByRole('cell', { name: 'Budget reached' })).toBeVisible()
    expect(runs.getByRole('link', { name: 'NKE' })).toHaveAttribute('href', '/runs?run=1')
  })

  it('asks for older runs', async () => {
    const older = usageRun({ run_id: 2, company: 'DECK' })
    const fetched = open((url) =>
      url.includes('offset=50') ? usageReport({ runs: [older] }) : usageReport({ more: true }),
    )
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Show older runs' }))

    expect(await within(await table(/^Runs/)).findByRole('rowheader', { name: /DECK/ })).toBeVisible()
    expect(within(await table(/^Runs/)).getByRole('rowheader', { name: /NKE/ })).toBeVisible()
    expect(fetched).toHaveBeenCalledWith('/api/usage?limit=50&offset=50', { method: 'GET' })
    expect(screen.queryByRole('button', { name: 'Show older runs' })).not.toBeInTheDocument()
    expect(document.activeElement).toContainElement(screen.getByRole('region', { name: 'Runs, newest first' }))
    expect(document.activeElement).not.toBe(document.body)
  })

  it('shows no run twice when one starts before older ones are asked for', async () => {
    const runs = [usageRun({ run_id: 2, company: 'LULU' }), usageRun({ run_id: 1, company: 'DECK' })]
    open((url) => {
      const older = url.includes('offset=50')
      return usageReport({ runs: [runs[older ? 1 : 0]], more: !older })
    })
    const button = await screen.findByRole('button', { name: 'Show older runs' })
    runs.unshift(usageRun({ run_id: 3, company: 'NKE' }))

    await userEvent.click(button)

    const table_ = within(await table(/^Runs/))
    expect(await table_.findByRole('rowheader', { name: /NKE/ })).toBeVisible()
    expect(table_.getAllByRole('rowheader', { name: /LULU/ })).toHaveLength(1)
  })

  it('shows an empty list in words', async () => {
    const none = usageTotal({ runs: 0, usage: [], estimated_usd: 0 })
    open(() => usageReport({ runs: [], totals: { all: none, by_company: [], by_kind: [] } }))

    expect(await screen.findByText('No run yet.')).toBeVisible()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('says why the usage was refused and tries again', async () => {
    let refused = true
    open(() => (refused ? new Response('{"error":"ZZZ is not a company"}', { status: 422 }) : usageReport()))

    expect(await screen.findByRole('alert')).toHaveTextContent('ZZZ is not a company')
    refused = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await table(/^Runs/)).toBeVisible()
  })
})

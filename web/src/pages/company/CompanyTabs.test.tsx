import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { Layout } from '../../api/panels.ts'
import { notOffered } from '../../features/quarter-update/testing.ts'
import { thread } from '../../features/thread/testing.ts'
import { panel, panelData } from '../../panels/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { CompanyPage } from './CompanyPage.tsx'
import { calm, layoutOf } from './testing.tsx'

const LAYOUT = layoutOf([
  panel({ id: 1, title: 'Revenue', tab: 'overview' }),
  panel({ id: 2, title: 'Return on invested capital', tab: 'overview', basis: 'annual' }),
  panel({ id: 3, title: 'Debt and cash', tab: 'cash-debt' }),
  panel({ id: 4, title: 'Revenue by segment', tab: 'sales-mix', basis: 'annual' }),
  panel({ id: 5, title: 'Income statement', tab: 'statements', basis: 'annual' }),
  panel({ id: 6, title: 'Quarterly results', tab: 'statements', basis: 'quarterly' }),
])

function open(at = '/companies/NKE', layout: Layout = LAYOUT) {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    },
  )
  const fetched = serve((_, url) => {
    if (url.endsWith('/api/companies/NKE')) return calm
    if (url.includes('/api/runs?')) return { runs: [], more: 0 }
    if (url.includes('/layout')) return layout
    if (url.includes('/peer_links')) return { rows: [{ ticker: 'NKE', peer: 'DECK' }] }
    if (url.includes('/explanations')) return { kind: 'panel_type', entries: [], more: 0 }
    if (url.endsWith('/quarter-update')) return notOffered
    if (url.includes('/research?')) return { latest: {}, items: [], more: 0 }
    if (url.includes('/thread?')) return thread([])
    if (url.endsWith('/api/companies')) return [company()]
    return panelData()
  })
  const router = createMemoryRouter([{ path: '/companies/:ticker', element: <CompanyPage /> }], {
    initialEntries: [at],
  })
  renderWithClient(<RouterProvider router={router} />)
  const asked = () => fetched.mock.calls.map(([url]) => /panels\/(\d+)\/data/.exec(url)?.[1]).filter(Boolean)
  const address = () => router.state.location.search + router.state.location.hash
  return { router, asked, address, fetched }
}

const index = () => within(screen.getByRole('navigation', { name: 'Company' }))
const tab = (name: string) => index().getByRole('link', { name })
const selected = () => index().getByRole('link', { current: 'page' }).textContent
const heading = (name: string) => index().findByRole('link', { name, current: 'page' })
const region = (name: string) => screen.findByRole('region', { name })

describe('the tabs of the company page', () => {
  it('shows one tab, named by its button, and leaves out the empty ones', async () => {
    open()
    await region('Revenue')

    expect(
      index()
        .getAllByRole('link')
        .map((each) => each.textContent),
    ).toEqual(['Overview', 'Cash & debt', 'Sales mix', 'Statements', 'Peers', 'Research', 'Questions', 'Projection'])
    expect(selected()).toBe('Overview')
    expect(screen.queryByRole('region', { name: 'Debt and cash' })).toBeNull()
  })

  it('writes the chosen tab in the address once, keeps the period, and goes back and forward', async () => {
    const { router, address } = open('/companies/NKE?period=quarterly')
    await region('Revenue')

    await userEvent.click(tab('Cash & debt'))
    await userEvent.click(tab('Cash & debt'))
    await region('Debt and cash')
    expect(address()).toBe('?period=quarterly#cash-debt')

    await act(() => router.navigate(-1))
    expect(selected()).toBe('Overview')
    expect(address()).toBe('?period=quarterly')

    await act(() => router.navigate(1))
    expect(selected()).toBe('Cash & debt')
  })

  it.each([
    ['#sales-mix', 'Sales mix'],
    ['#panel-6', 'Statements'],
    ['#unknown', 'Overview'],
    ['#insiders', 'Overview'],
  ])('opens %s on %s without changing the address', async (hash, label) => {
    const { address } = open(`/companies/NKE${hash}`)

    await heading(label)
    expect(selected()).toBe(label)
    expect(address()).toBe(hash)
  })

  it('opens the first tab with panels when Overview has none', async () => {
    open('/companies/NKE', layoutOf([panel({ id: 3, title: 'Debt and cash', tab: 'cash-debt' })]))

    await heading('Cash & debt')
    expect(selected()).toBe('Cash & debt')
    expect(tab('Overview')).toBeVisible()
  })

  it('asks for the data of the open tab only, and shows a tab it returns to at once', async () => {
    const { asked } = open()
    await vi.waitFor(() => expect(screen.getAllByRole('slider', { name: /FY2024 – FY2026/ })).toHaveLength(2))
    expect(asked()).toEqual(['1', '2'])

    await userEvent.click(tab('Cash & debt'))
    await vi.waitFor(() => expect(asked()).toEqual(['1', '2', '3']))
    await userEvent.click(screen.getByRole('radio', { name: 'Quarterly' }))
    await vi.waitFor(() => expect(asked()).toEqual(['1', '2', '3', '3']))

    await userEvent.click(screen.getByRole('radio', { name: 'Annual' }))
    await userEvent.click(tab('Overview'))
    expect(within(await region('Revenue')).queryByText('Loading')).toBeNull()
  })

  it('moves the focus by the arrow keys, Home and End, and chooses by Enter', async () => {
    open()
    await region('Revenue')
    act(() => tab('Overview').focus())

    await userEvent.keyboard('{ArrowLeft}')
    expect(tab('Projection')).toHaveFocus()
    await userEvent.keyboard('{ArrowRight}')
    expect(tab('Overview')).toHaveFocus()
    await userEvent.keyboard('{End}{Home}{ArrowRight}')
    expect(tab('Cash & debt')).toHaveFocus()
    expect(selected()).toBe('Overview')

    await userEvent.keyboard('{Enter}')
    expect(selected()).toBe('Cash & debt')
    expect(tab('Cash & debt')).toHaveAttribute('aria-current', 'page')
  })

  it('keeps the period across a tab where nothing switches, which says what it shows', async () => {
    open('/companies/NKE?period=quarterly')
    await region('Revenue')
    expect(screen.getByText('FY2027 Q1 · Ended 31 Aug 2026')).toBeInTheDocument()

    await userEvent.click(tab('Sales mix'))
    expect(screen.getByText('Annual only')).toBeInTheDocument()
    expect(screen.queryByRole('radio')).toBeNull()
    await userEvent.click(tab('Statements'))
    expect(screen.getByText('Periods as filed')).toBeInTheDocument()

    await userEvent.click(tab('Cash & debt'))
    expect(screen.getByRole('radio', { name: 'Quarterly' })).toBeChecked()
  })

  it('marks a panel that stays annual among quarters', async () => {
    open()
    await region('Return on invested capital')
    const titleRow = (name: string) => within(screen.getByRole('heading', { level: 3, name }).parentElement!)
    expect(titleRow('Return on invested capital').queryByText('Annual')).toBeNull()

    await userEvent.click(screen.getByRole('radio', { name: 'Quarterly' }))

    expect(titleRow('Return on invested capital').getByText('Annual')).toBeInTheDocument()
    expect(titleRow('Revenue').queryByText('Annual')).toBeNull()
  })

  it('moves to a statement and is ready for the next choice', async () => {
    open('/companies/NKE#statements')
    const list = await screen.findByRole('combobox', { name: 'Jump to statement' })

    await userEvent.selectOptions(list, 'Quarterly results')

    expect(await region('Quarterly results')).toHaveFocus()
    expect(list).toHaveDisplayValue('Jump to statement')
  })

  it('edits the peers even when the subject has no comparison panels', async () => {
    open('/companies/NKE#peers')

    expect(await screen.findByRole('button', { name: 'Remove DECK' })).toBeInTheDocument()
  })

  it('closes an open dialog when its tab is left', async () => {
    const { router } = open('/companies/NKE')
    await region('Revenue')
    await userEvent.click(tab('Cash & debt'))
    await region('Debt and cash')
    await userEvent.click(screen.getByRole('button', { name: 'Debt and cash actions' }))
    await userEvent.click(screen.getByRole('button', { name: 'Explain' }))
    const dialog = screen.getByRole<HTMLDialogElement>('dialog')

    await act(() => router.navigate(-1))

    await vi.waitFor(() => expect(dialog).not.toBeVisible())
  })

  it('keeps the first chart before the latest quarter on a phone', async () => {
    vi.stubGlobal('matchMedia', () => Object.assign(new EventTarget(), { matches: true }))
    const quarter = panel({ id: 2, title: 'Latest quarter', type: 'built_table', table: 'quarter_results' })
    open('/companies/NKE', layoutOf([panel({ id: 1, title: 'Revenue and margins' }), quarter]))

    await region('Latest quarter')
    expect(screen.getAllByRole('heading', { level: 3 }).map((each) => each.textContent)).toEqual([
      'Revenue and margins',
      'Latest quarter',
    ])
  })
})

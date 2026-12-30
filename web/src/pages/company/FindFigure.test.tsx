import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { panel, panelData, table } from '../../panels/testing.ts'
import { layoutOf, line, openCompany } from './testing.tsx'

const LAYOUT = layoutOf([
  panel({ id: 1, title: 'Revenue' }),
  panel({ id: 5, title: 'Balance sheet', type: 'built_table', tab: 'statements' }),
  panel({ id: 3, title: 'Return on invested capital', tab: 'growth-returns', basis: 'annual' }),
])

const LINES = [
  line({ panel_id: 1, label: 'Revenue', panel: 'Revenue' }),
  line({
    panel_id: 3,
    tab: 'growth-returns',
    label: 'Return on invested capital',
    panel: 'Return on invested capital',
    abbreviations: ['roic'],
    annual_only: true,
  }),
  line({ panel_id: 5, tab: 'statements', label: 'Total debt', panel: 'Balance sheet', kind: 'row', row: 1 }),
]

const STATEMENT = table(
  ['', 'FY2026'],
  [
    ['Cash', 1],
    ['Total debt', 2],
  ],
  { preview_rows: [0] },
)

function open(path = '/companies/NKE') {
  return openCompany((method, url) => {
    if (url.includes('/companies/search')) return []
    if (url.includes('/layout/lines')) return { company: 'NKE', lines: LINES, more: 0 }
    if (url.includes('/layout') && method === 'GET') return LAYOUT
    if (url.includes('/panels/5/data')) {
      return panelData({ type: 'built_table', title: 'Balance sheet', periods: [], series: [], table: STATEMENT })
    }
    return undefined
  }, path)
}

const button = () => screen.findByRole('button', { name: 'Search companies and figures' })
const address = () => screen.getByTestId('address').textContent

async function find(query: string, result: RegExp) {
  await userEvent.click(await button())
  const dialog = screen.getByRole('dialog', { name: 'Search companies and figures' })
  await userEvent.type(within(dialog).getByRole('searchbox', { name: 'Company, ticker or figure' }), query)
  await userEvent.click(await within(dialog).findByRole('button', { name: result }))
}

describe('Search companies and figures', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        disconnect() {}
      },
    )
  })

  it('reads the lines only when it is opened, and names the tab of each result', async () => {
    const { asked } = open()
    await button()
    expect(asked('/layout/lines')).toEqual([])

    await userEvent.click(await button())

    expect(
      await screen.findByRole('button', { name: /Return on invested capital\s*Growth & returns/ }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Total debt/ })).toBeNull()
  })

  it('returns the focus to its button on Escape', async () => {
    open()
    await userEvent.click(await button())

    await userEvent.type(screen.getByRole('searchbox'), 'debt{Escape}')

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(await button()).toHaveFocus()
  })

  it('says when nothing matches', async () => {
    open()
    await userEvent.click(await button())

    await userEvent.type(screen.getByRole('searchbox'), 'zzz')

    expect(await screen.findByText(/No matches for “zzz”/)).toHaveAttribute('role', 'status')
    await userEvent.click(screen.getByRole('button', { name: 'Clear search' }))
    expect(screen.getByRole('searchbox')).toHaveFocus()
  })

  it('opens the tab of a row, shows the table at all data, and marks and focuses the row', async () => {
    const { fetched } = open()

    await find('total debt', /Total debt/)

    const row = await screen.findByRole('row', { name: /Total debt/ })
    await waitFor(() => expect(row).toHaveFocus())
    expect(row).toHaveAttribute('data-found')
    expect(address()).toBe('#panel-5')
    await userEvent.click(screen.getByRole('button', { name: 'Balance sheet actions' }))
    expect(screen.getByRole('radio', { name: 'All data' })).toBeChecked()
    expect(fetched.mock.calls.filter(([, init]) => init?.method === 'PUT')).toEqual([])
  })

  it('marks the row of a breakdown member, and only the row of exactly that name', async () => {
    const member = line({ panel_id: 1, label: 'Europe', panel: 'Revenue', key: 'regions/Europe', kind: 'series' })
    const rows = table(
      ['', 'FY2026'],
      [
        ['Europe and Africa', 1],
        ['Europe', 2],
      ],
    )
    openCompany((method, url) => {
      if (url.includes('/layout/lines')) return { company: 'NKE', lines: [member], more: 0 }
      if (url.includes('/layout') && method === 'GET') return layoutOf([panel({ id: 1, type: 'bar' })])
      if (url.includes('/panels/1/data')) return panelData({ type: 'bar', table: rows })
      return undefined
    }, '/companies/NKE')

    await find('europe', /Europe/)

    const row = (await screen.findByRole('rowheader', { name: 'Europe' })).closest('tr')!
    await waitFor(() => expect(row).toHaveAttribute('data-found'))
    expect(screen.getByRole('rowheader', { name: 'Europe and Africa' }).closest('tr')).not.toHaveAttribute('data-found')
  })

  it('switches to Annual for a figure that is only annual, and focuses its panel', async () => {
    open('/companies/NKE?period=quarterly')

    await find('roic', /Return on invested capital/)

    await waitFor(() => expect(screen.getByRole('region', { name: 'Return on invested capital' })).toHaveFocus())
    expect(address()).toBe('?period=quarterly#growth-returns')
  })

  it('takes the first result on Enter', async () => {
    open()
    await userEvent.click(await button())
    await screen.findByRole('button', { name: /Return on invested capital/ })

    await userEvent.type(screen.getByRole('searchbox'), 'total{Enter}')

    await waitFor(() => expect(address()).toBe('#panel-5'))
  })
})

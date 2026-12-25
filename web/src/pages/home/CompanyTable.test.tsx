import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'

import { useCompanies, type CompanyEntry } from '../../api/companies.ts'
import { CompanyTable } from './CompanyTable.tsx'
import { company, renderWithClient, serve } from '../../testing.tsx'

const ZIBB = company({ ticker: 'ZIBB', name: 'Zibble Orchard', depth: 'researched' })
const BLOP = company({ ticker: 'BLOP', name: 'Bloppo Bank', attention: ['data is more than seven days old'] })
const FLUM = company({ ticker: 'FLUM', name: 'Flumple Works', depth: 'projected' })

const tickers = () =>
  screen.queryAllByRole('rowheader').map((header) => within(header).getByText(/^[A-Z]+$/).textContent)

const inRouter = (ui: ReactNode) => renderWithClient(<MemoryRouter>{ui}</MemoryRouter>)
const renderTable = (companies: CompanyEntry[]) => inRouter(<CompanyTable companies={companies} />)

describe('CompanyTable', () => {
  it('keeps the order the service answers', () => {
    renderTable([ZIBB, BLOP, FLUM])

    expect(screen.getByRole('table', { name: 'Favourites first' })).toBeVisible()
    expect(screen.getByRole('table').querySelector('caption')).toHaveTextContent('Favourites first · Revenue')
    expect(tickers()).toEqual(['ZIBB', 'BLOP', 'FLUM'])
    expect(screen.getByRole('status')).toHaveTextContent('3 companies')
  })

  it('filters by text, depth and attention', async () => {
    renderTable([ZIBB, BLOP, FLUM])
    const user = userEvent.setup()
    const search = screen.getByRole('searchbox', { name: 'Search name or ticker' })
    const depth = screen.getByRole('combobox', { name: 'Depth' })
    const attention = screen.getByRole('checkbox', { name: 'Needs attention' })

    await user.type(search, 'orchard')
    expect(tickers()).toEqual(['ZIBB'])
    expect(screen.getByRole('status')).toHaveTextContent('1 company')
    await user.clear(search)
    await user.type(search, 'flum')
    expect(tickers()).toEqual(['FLUM'])
    await user.clear(search)

    await user.selectOptions(depth, 'Projected')
    expect(tickers()).toEqual(['FLUM'])
    await user.selectOptions(depth, 'All')

    await user.click(attention)
    expect(tickers()).toEqual(['BLOP'])

    await user.selectOptions(depth, 'Projected')
    expect(tickers()).toEqual([])
    expect(screen.getByText('No company matches these filters.')).toBeVisible()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('reorders after a favourite is toggled', async () => {
    let favourite = false
    serve((method) => {
      if (method === 'PUT') {
        favourite = true
        return { ticker: 'ZIBB', favourite }
      }
      const zibb = { ...ZIBB, favourite }
      return favourite ? [zibb, BLOP] : [BLOP, zibb]
    })
    function Listed() {
      const { data } = useCompanies()
      return data ? <CompanyTable companies={data} /> : null
    }
    inRouter(<Listed />)
    await screen.findByRole('table')
    expect(tickers()).toEqual(['BLOP', 'ZIBB'])

    await userEvent.click(screen.getByRole('button', { name: 'Favourite ZIBB' }))

    await waitFor(() => expect(tickers()).toEqual(['ZIBB', 'BLOP']))
    expect(screen.getByRole('button', { name: 'Favourite ZIBB' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Favourite ZIBB' })).toHaveFocus()
  })
})

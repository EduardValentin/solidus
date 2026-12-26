import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import type { CompanyStatus } from '../../api/companies.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { Gaps } from './Gaps.tsx'
import { calm } from './testing.tsx'

const cfo = {
  line_item: 'cfo',
  label: 'Cash flow from operations',
  problem: 'no source found',
  fiscal_years: [2017, 2018, 2019, 2026],
}

function show(gaps: CompanyStatus['gaps']) {
  serve((_, url) => (url.includes('/run-kinds') ? { kinds: [], budget_limit_usd: 50 } : { runs: [], more: 0 }))
  return renderWithClient(<Gaps company={{ ...calm, gaps }} onStarted={() => {}} />)
}

describe('Gaps', () => {
  it('counts the gaps and lists them in a dialog, where they are closed', async () => {
    show({ line_items: [cfo], breakdowns: ['regions', 'channels'] })
    const count = screen.getByRole('button', { name: '3 data gaps' })

    await userEvent.click(count)

    const dialog = screen.getByRole('dialog', { name: '3 data gaps' })
    expect(within(dialog).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Cash flow from operations: no source found (FY2017 – FY2019, FY2026)',
      'No revenue breakdown by region',
      'No revenue breakdown by sales channel',
    ])
    expect(await within(dialog).findByRole('button', { name: 'Close gaps' })).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(count).toHaveFocus()
  })

  it('stays open when closing them is not confirmed', async () => {
    show({ line_items: [], breakdowns: ['regions'] })
    await userEvent.click(screen.getByRole('button', { name: '1 data gap' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Close gaps' }))

    const confirmation = screen.getByRole('dialog', { name: 'Close gaps' })
    await userEvent.click(within(confirmation).getByRole('button', { name: 'Close' }))

    expect(screen.queryByRole('dialog', { name: 'Close gaps' })).toBeNull()
    expect(screen.getByRole('dialog', { name: '1 data gap' })).toHaveAttribute('open')
  })

  it.each([null, { line_items: [], breakdowns: [] }])('is absent without gaps, %j', (gaps) => {
    expect(show(gaps).container).toBeEmptyDOMElement()
  })
})

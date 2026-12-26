import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import type { CompanyStatus } from '../../api/companies.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { Gaps } from './Gaps.tsx'
import { calm } from './testing.tsx'

const gap = (label: string, problem: string, fiscal_years: number[]) => ({ line_item: label, label, problem, fiscal_years })
const UNSOURCED = 'no source found'
const DIFFERS = 'differs from the filed statement'
const cfo = gap('Cash flow from operations', UNSOURCED, [2017, 2018, 2019, 2026])
const both = gap('Debt repaid', `${UNSOURCED}; ${DIFFERS}`, [2020])

const listed = (heading: string) =>
  within(screen.getByRole('list', { name: heading, hidden: true }))
    .getAllByRole('listitem', { hidden: true })
    .map((item) => item.textContent)

function show(gaps: CompanyStatus['gaps']) {
  serve((_, url) => (url.includes('/run-kinds') ? { kinds: [], budget_limit_usd: 50 } : { runs: [], more: 0 }))
  return renderWithClient(<Gaps company={{ ...calm, gaps }} onStarted={() => {}} />)
}

describe('Gaps', () => {
  it('lists each entry under the sentence Home says, and counts the entries', async () => {
    const sentences = [
      '2 line items have no source',
      '1 line item differs from the filed statement',
      '2 revenue breakdowns are missing',
    ]
    show({ line_items: [cfo, both], breakdowns: ['regions', 'channels'], sentences })
    const count = screen.getByRole('button', { name: '5 data gaps' })

    await userEvent.click(count)

    const dialog = screen.getByRole('dialog', { name: '5 data gaps' })
    expect(within(dialog).getAllByRole('heading', { level: 3 }).map((each) => each.textContent)).toEqual(sentences)
    expect(listed(sentences[0]!)).toEqual([
      'Cash flow from operations: no source found (FY2017 – FY2019, FY2026)',
      'Debt repaid: no source found; differs from the filed statement (FY2020)',
    ])
    expect(listed(sentences[1]!)).toEqual(['Debt repaid: no source found; differs from the filed statement (FY2020)'])
    expect(listed(sentences[2]!)).toEqual(['No revenue breakdown by region', 'No revenue breakdown by sales channel'])
    expect(await within(dialog).findByRole('button', { name: 'Close gaps' })).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(count).toHaveFocus()
  })

  it('folds a long list under its sentence', async () => {
    const line_items = Array.from({ length: 6 }, (_, place) => gap(`Item ${place}`, UNSOURCED, [2026]))
    show({ line_items, breakdowns: [], sentences: ['6 line items have no source'] })

    await userEvent.click(screen.getByRole('button', { name: '6 data gaps' }))

    const fold = screen.getByText('Show all 6')
    expect(screen.getByRole('heading', { level: 3, name: '6 line items have no source' })).toBeVisible()
    expect(screen.getByText('Item 0: no source found (FY2026)')).not.toBeVisible()
    await userEvent.click(fold)
    expect(screen.getByText('Item 0: no source found (FY2026)')).toBeVisible()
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

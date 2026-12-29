import { useState } from 'react'
import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import type { CompanyStatus } from '../../api/companies.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { Gaps } from './Gaps.tsx'
import { calm } from './testing.ts'

const entry = (label: string, ...fiscal_years: number[]) => ({ label, fiscal_years })
const group = (sentence: string, ...entries: ReturnType<typeof entry>[]) => ({ sentence, entries })

const listed = (heading: string) =>
  within(screen.getByRole('list', { name: heading, hidden: true }))
    .getAllByRole('listitem', { hidden: true })
    .map((item) => item.textContent)

function show(gaps: CompanyStatus['gaps']) {
  serve((_, url) => (url.includes('/run-kinds') ? { kinds: [], budget_limit_usd: 50 } : { runs: [], more: 0 }))
  function Example() {
    const [open, setOpen] = useState(false)
    return <Gaps open={open} setOpen={setOpen} company={{ ...calm, gaps }} onStarted={() => {}} />
  }
  return renderWithClient(<Example />)
}

describe('Gaps', () => {
  it('lists the groups as the service gives them, and counts their entries', async () => {
    const sentences = [
      '2 line items have no source',
      '1 line item differs from the filed statement',
      '2 revenue breakdowns are missing',
    ]
    show({
      groups: [
        group(sentences[0]!, entry('Cash flow from operations', 2017, 2018, 2019, 2026), entry('Debt repaid', 2021)),
        group(sentences[1]!, entry('Debt repaid', 2020)),
        group(sentences[2]!, entry('No revenue breakdown by region'), entry('No revenue breakdown by sales channel')),
      ],
    })
    const count = screen.getByRole('button', { name: '5 data gaps' })

    await userEvent.click(count)

    const dialog = screen.getByRole('dialog', { name: '5 data gaps' })
    expect([...dialog.querySelectorAll('summary')].map((each) => each.textContent)).toEqual(sentences)
    expect(listed(sentences[0]!)).toEqual([
      'Cash flow from operations (FY2017 – FY2019, FY2026)',
      'Debt repaid (FY2021)',
    ])
    expect(listed(sentences[1]!)).toEqual(['Debt repaid (FY2020)'])
    expect(listed(sentences[2]!)).toEqual(['No revenue breakdown by region', 'No revenue breakdown by sales channel'])
    expect(await within(dialog).findByRole('button', { name: 'Close gaps' })).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(count).toHaveFocus()
  })

  it('opens the first group and folds its list under its sentence', async () => {
    const entries = Array.from({ length: 6 }, (_, place) => entry(`Item ${place}`, 2026))
    show({ groups: [group('6 line items have no source', ...entries)] })

    await userEvent.click(screen.getByRole('button', { name: '6 data gaps' }))

    const fold = screen.getByText('6 line items have no source')
    expect(screen.getByText('Item 0 (FY2026)')).toBeVisible()
    await userEvent.click(fold)
    expect(screen.getByText('Item 0 (FY2026)')).not.toBeVisible()
  })

  it('stays open when closing them is not confirmed', async () => {
    show({ groups: [group('1 revenue breakdown is missing', entry('No revenue breakdown by region'))] })
    await userEvent.click(screen.getByRole('button', { name: '1 data gap' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Close gaps' }))

    const confirmation = screen.getByRole('dialog', { name: 'Close gaps' })
    await userEvent.click(within(confirmation).getByRole('button', { name: 'Close' }))

    expect(screen.queryByRole('dialog', { name: 'Close gaps' })).toBeNull()
    expect(screen.getByRole('dialog', { name: '1 data gap' })).toBeVisible()
  })

  it.each([
    ['reported', 12000000, 'Reported $12,000,000'],
    ['confirmed_zero', 0, 'Confirmed zero'],
    ['not_separately_disclosed', null, 'Not separately disclosed'],
  ] as const)('keeps %s evidence available after the last gap closes', async (outcome, value, description) => {
    const passage = 'The full passage from the annual report.'
    show({ groups: [], evidence: [
      { label: 'Interest expense', fiscal_year: 2025, outcome, value, passage, scale_passage: null, accession: 'acc' },
    ] })

    await userEvent.click(screen.getByRole('button', { name: 'Filing evidence' }))

    expect(screen.getByText('Interest expense · FY2025')).toBeVisible()
    expect(screen.getByText(description)).toBeVisible()
    expect(screen.getByText(passage)).toBeVisible()
    expect(screen.getByText('Form 10-K · acc')).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Close gaps' })).toBeNull()
  })

  it.each([null, { groups: [] }])('is absent without gaps, %j', (gaps) => {
    expect(show(gaps).container).toBeEmptyDOMElement()
  })
})

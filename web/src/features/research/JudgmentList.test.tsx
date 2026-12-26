import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithRouter } from '../../testing.tsx'
import { JudgmentList } from './JudgmentList.tsx'
import { judgment, section, serveRuns } from './testing.ts'

const ITEMS = [
  section(),
  judgment('statement:income_statement', { title: 'Income statement', level: 'watch', text: 'Margin fell.' }),
  judgment('statement:balance_sheet', { needs_renewal: true, rests_on: 'FY2025' }),
  judgment('statement:cash_flow', { title: 'Cash flow statement', state: 'has_findings', level: null, findings_count: 2 }),
  judgment('statement:debt', { title: 'Debt and its footnotes', state: 'missing', level: null, text: null }),
]

function show() {
  serveRuns()
  return renderWithRouter(<JudgmentList ticker="NKE" items={ITEMS} />)
}

const row = (title: string) => screen.getByText(title).closest('li')!

describe('JudgmentList', () => {
  it('lists the standard judgments in order with their levels', () => {
    show()

    const list = screen.getByRole('list', { name: 'Financial judgments' })
    const rows = within(list).getAllByRole('listitem').filter((each) => each.parentElement === list)
    const titles = ['Income statement', 'Balance sheet', 'Cash flow statement', 'Debt and its footnotes']
    expect(rows).toEqual(titles.map(row))
    expect(row('Income statement').querySelector('summary')).toHaveTextContent('Watch')
    expect(row('Balance sheet').querySelector('summary')).toHaveTextContent('Needs renewal · rests on FY2025')
  })

  it('opens a reason in place', async () => {
    show()
    const user = userEvent.setup()
    const details = row('Income statement').querySelector('details')!
    expect(details).not.toHaveAttribute('open')

    await user.click(within(details).getByText('Income statement'))

    expect(details).toHaveAttribute('open')
    expect(within(details).getByText('Margin fell.')).toBeVisible()
    expect(details).toHaveAttribute('id', 'judgment-statement-income_statement')

    await user.keyboard('{Escape}')

    expect(details).not.toHaveAttribute('open')
    expect(details.querySelector('summary')).toHaveFocus()
  })

  it('says written and withheld for one with findings', () => {
    show()
    const withheld = row('Cash flow statement')

    expect(within(withheld).getByText('Written, but withheld: 2 findings')).toBeVisible()
    expect(withheld.querySelector('details')).toBeNull()
    expect(within(withheld).getByRole('button', { name: 'Judge again' })).toBeVisible()
  })

  it('offers judge this for a missing one', () => {
    show()
    const missing = row('Debt and its footnotes')

    expect(within(missing).getByText('Not written')).toBeVisible()
    expect(missing.querySelector('details')).toBeNull()
    expect(within(missing).getByRole('button', { name: 'Judge this' })).toBeVisible()
  })
})

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { renderWithClient } from '../../testing.tsx'
import { run } from '../runs/testing.ts'
import { JudgeAgainDialog } from './JudgeAgainDialog.tsx'
import { judgment, section, serveRuns, startedWith } from './testing.ts'

const items = [
  section(),
  judgment('statement:income_statement', { title: 'Income statement' }),
  judgment('statement:balance_sheet', { title: 'Balance sheet', needs_renewal: true }),
  judgment('statement:cash_spent', { title: 'How cash was spent', state: 'missing', level: null }),
  judgment('statement:insider_transactions', { title: 'Insider transactions', needs_renewal: true }),
  judgment('panel:7', { title: 'Revenue', needs_renewal: true }),
]

describe('JudgeAgainDialog', () => {
  it('lists the judgments that need renewal first', async () => {
    serveRuns()
    renderWithClient(<JudgeAgainDialog ticker="NKE" items={items} />)

    await userEvent.click(await screen.findByRole('button', { name: 'Judge again' }))

    expect(screen.getAllByRole('option').map((option) => option.textContent)).toEqual([
      'Balance sheet',
      'Insider transactions',
      'Income statement',
      'How cash was spent',
    ])
  })

  it('starts a run for the judgment chosen', async () => {
    const fetched = serveRuns()
    const onStarted = vi.fn()
    renderWithClient(<JudgeAgainDialog ticker="NKE" items={items} onStarted={onStarted} />)

    await userEvent.click(await screen.findByRole('button', { name: 'Judge again' }))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Judgment' }), 'Income statement')
    await userEvent.click(screen.getByRole('button', { name: 'Continue' }))
    expect(screen.getByRole('dialog', { name: 'Judge again' })).toHaveTextContent(
      'Judges Income statement from the stored figures and documents.',
    )
    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(2))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    await vi.waitFor(() => expect(onStarted).toHaveBeenCalled())
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(startedWith(fetched)).toEqual([
      ['/api/runs', { kind: 'judgment', company: 'NKE', request: { target: 'statement:income_statement' }, budget_usd: 2 }],
    ])
  })

  it('is disabled while a run works', async () => {
    serveRuns([run({ kind: 'research' })])
    renderWithClient(<JudgeAgainDialog ticker="NKE" items={items} />)
    const button = screen.getByRole('button', { name: 'Judge again' })

    await vi.waitFor(() => expect(button).toHaveAccessibleDescription('A run is working for this company'))
    await userEvent.click(button)

    expect(screen.queryByRole('dialog')).toBeNull()
  })
})

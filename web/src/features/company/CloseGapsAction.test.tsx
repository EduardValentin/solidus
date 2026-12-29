import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { run } from '../runs/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { Gaps } from './Gaps.tsx'
import { calm } from './testing.ts'

const gapped: CompanyStatus = {
  ...calm,
  gaps: {
    groups: [
      {
        sentence: '1 revenue breakdown is missing',
        entries: [{ label: 'No revenue breakdown by region', fiscal_years: [] }],
      },
    ],
  },
}
const completed = run({
  status: 'completed',
  status_label: 'completed',
  result: 'Regions are not reported.',
  finished_at: '2026-12-24T12:00:00Z',
})

function show({ company = gapped, active = [] as Run[], last = [] as Run[], onStarted = vi.fn() } = {}) {
  const fetched = serve((method, url) => {
    if (method === 'POST') return run({ id: 9, status: 'queued' })
    if (url.includes('/run-kinds'))
      return { kinds: [{ kind: 'close_gaps', default_budget_usd: 3 }], budget_limit_usd: 50 }
    if (url.includes('active=true')) return { runs: active, more: 0 }
    return { runs: last, more: 0 }
  })
  renderWithClient(<Gaps company={company} open setOpen={vi.fn()} onStarted={onStarted} />)
  return { fetched, onStarted }
}

const offered = () => screen.queryByRole('button', { name: 'Close gaps' })
const answered = (fetched: ReturnType<typeof serve>) => vi.waitFor(() => expect(fetched).toHaveBeenCalledTimes(2))

describe('CloseGapsAction', () => {
  it('is offered when the company has gaps', async () => {
    const { fetched, onStarted } = show()

    await userEvent.click(await screen.findByRole('button', { name: 'Close gaps' }))
    expect(screen.getByRole('dialog', { name: 'Close gaps' })).toHaveTextContent(
      'The agent checks the statements of NKE and its peers. For gaps that remain, it can cite the annual report for an amount, an explicit zero or a line that is not separately disclosed. Unclear gaps stay open.',
    )
    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(3))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    await vi.waitFor(() => expect(onStarted).toHaveBeenCalledWith(expect.objectContaining({ id: 9 })))
    expect(screen.queryByRole('dialog', { name: 'Close gaps' })).toBeNull()
    expect(fetched).toHaveBeenCalledWith(
      '/api/runs',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ kind: 'close_gaps', company: 'NKE', request: {}, budget_usd: 3 }),
      }),
    )
  })

  it.each(['running', 'queued'] as const)('is not offered while a close-gaps run works, %s', async (status) => {
    const { fetched } = show({ active: [run({ status })] })

    await answered(fetched)
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(offered()).toBeNull()
  })

  it('is not offered without gaps', () => {
    const { fetched } = show({ company: calm })

    expect(offered()).toBeNull()
    expect(fetched).not.toHaveBeenCalled()
  })

  it('shows when closing was last tried and its result', async () => {
    show({ last: [completed] })

    expect(
      await screen.findByText('Closing was last tried on 24 Dec 2026: Regions are not reported.'),
    ).toBeInTheDocument()
  })

  it.each([
    [{ status: 'failed', error: 'interrupted by a restart' } as const, 'interrupted by a restart'],
    [{ status: 'cancelled', status_label: 'cancelled' } as const, 'cancelled'],
  ])('says how a run without a result ended', async (ending, words) => {
    show({ last: [run({ ...ending, finished_at: '2026-12-24T12:00:00Z' })] })

    expect(await screen.findByText(`Closing was last tried on 24 Dec 2026: ${words}`)).toBeInTheDocument()
  })
})

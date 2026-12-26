import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { Projection } from '../../api/projections.ts'
import type { Run } from '../../api/runs.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { fakeStreams, run } from '../runs/testing.ts'
import { VerdictAction } from './VerdictAction.tsx'

const KINDS = { kinds: [{ kind: 'verdict', default_budget_usd: 5 }], budget_limit_usd: 50 }
const REASON = 'Settle the projection first'
const judging = (changes: Partial<Run> = {}) => run({ id: 9, kind: 'verdict', ...changes })

function show({ state = 'settled' as Projection['state'], active = [] as Run[], read = () => judging() } = {}) {
  const fetched = serve((method, url) => {
    if (method === 'POST') return judging()
    if (url.includes('/run-kinds')) return KINDS
    if (url.includes('active=true')) return { runs: active, more: 0 }
    return read()
  })
  return { fetched, ...renderWithRouter(<VerdictAction ticker="NKE" state={state} />) }
}

describe('VerdictAction', () => {
  let streams: ReturnType<typeof fakeStreams>
  beforeEach(() => void (streams = fakeStreams()))

  it.each(['proposed', 'changed_since_settled'] as const)(
    'is disabled with the reason until the projection is settled (%s)',
    async (state) => {
      show({ state })

      const button = await screen.findByRole('button', { name: 'Get the verdict' })
      expect(button).toHaveAttribute('aria-disabled', 'true')
      expect(button).toHaveAccessibleDescription(REASON)
      expect(screen.getByText(REASON)).toBeVisible()
    },
  )

  it('starts the run', async () => {
    const { fetched } = show()

    await userEvent.click(await screen.findByRole('button', { name: 'Get the verdict' }))
    expect(screen.queryByText(REASON)).toBeNull()
    expect(screen.getByRole('dialog', { name: 'Get the verdict' })).toHaveTextContent(
      'An agent answers the ten questions for NKE from its research and its settled projection.',
    )
    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(5))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    const heading = await screen.findByRole('heading', { level: 2, name: 'NKE · Verdict' })
    await vi.waitFor(() => expect(heading).toHaveFocus())
    expect(screen.queryByRole('button', { name: 'Get the verdict' })).toBeNull()
    expect(fetched).toHaveBeenCalledWith(
      '/api/runs',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ kind: 'verdict', company: 'NKE', request: {}, budget_usd: 5 }),
      }),
    )
  })

  it('follows the working verdict and no run of another kind', async () => {
    show({ active: [run({ id: 4, kind: 'propose_projection' }), judging()] })

    expect(await screen.findByRole('heading', { level: 2, name: 'NKE · Verdict' })).toBeVisible()
    expect(screen.getAllByRole('heading', { level: 2 })).toHaveLength(1)
  })

  it('reads the verdict and the research again when the run ends', async () => {
    let ended = false
    const active = [judging()]
    const { client } = show({ active, read: () => judging({ status: ended ? 'completed' : 'running' }) })
    await vi.waitFor(() => expect(streams).toHaveLength(1))
    const invalidated = vi.spyOn(client, 'invalidateQueries')

    ended = true
    active.pop()
    streams[0].end()

    await vi.waitFor(() => expect(invalidated).toHaveBeenCalledWith({ queryKey: ['verdict', 'NKE'] }))
    expect(invalidated).toHaveBeenCalledWith({ queryKey: ['research', 'NKE'] })
    expect(await screen.findByRole('button', { name: 'Get the verdict' })).toHaveAttribute('aria-disabled', 'false')
    expect(screen.getByRole('heading', { level: 2, name: 'NKE · Verdict' })).toBeVisible()
  })
})

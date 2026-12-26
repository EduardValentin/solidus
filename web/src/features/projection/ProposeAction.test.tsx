import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { fakeStreams, run } from '../runs/testing.ts'
import { ProposeAction } from './ProposeAction.tsx'

const KINDS = { kinds: [{ kind: 'propose_projection', default_budget_usd: 5 }], budget_limit_usd: 50 }
const proposing = (changes: Partial<Run> = {}) => run({ id: 9, kind: 'propose_projection', ...changes })

function show({
  offer = 'first' as 'first' | 'again',
  active = [] as Run[],
  start = (): unknown => proposing(),
  proposal_refusal = null as string | null,
} = {}) {
  const fetched = serve((method, url) => {
    if (method === 'POST') return start()
    if (url.endsWith('/companies/NKE')) return { ticker: 'NKE', jobs: [], proposal_refusal }
    if (url.includes('/run-kinds')) return KINDS
    if (url.includes('active=true')) return { runs: active, more: 0 }
    return proposing()
  })
  renderWithRouter(<ProposeAction ticker="NKE" offer={offer} />)
  return fetched
}

async function startIt(label = 'Propose a projection') {
  await userEvent.click(await screen.findByRole('button', { name: label }))
  await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(5))
  await userEvent.click(screen.getByRole('button', { name: 'Start' }))
}

describe('ProposeAction', () => {
  beforeEach(() => void fakeStreams())

  it('starts the run and shows its progress', async () => {
    const fetched = show()

    await userEvent.click(await screen.findByRole('button', { name: 'Propose a projection' }))
    expect(screen.getByRole('dialog', { name: 'Propose a projection' })).toHaveTextContent(
      'An agent proposes a bull, a base and a bear case for NKE from its research.',
    )
    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(5))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    const heading = await screen.findByRole('heading', { level: 2, name: /NKE/ })
    await vi.waitFor(() => expect(heading).toHaveFocus())
    expect(screen.queryByRole('button', { name: /^Propose/ })).toBeNull()
    expect(fetched).toHaveBeenCalledWith(
      '/api/runs',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ kind: 'propose_projection', company: 'NKE', request: {}, budget_usd: 5 }),
      }),
    )
  })

  it('shows a refusal with its reasons', async () => {
    const reason = 'NKE is not researched; run research first'
    show({ start: () => Response.json({ error: 'refused', reasons: [reason] }, { status: 422 }) })

    await startIt()

    expect(await screen.findByText(reason)).toBeVisible()
    expect(screen.getByRole('dialog')).toBeVisible()
  })

  it('cannot be pressed while the service would refuse, and says why', async () => {
    const reason = 'NKE is not researched; run research first'
    show({ proposal_refusal: reason })

    const button = await screen.findByRole('button', { name: 'Propose a projection' })
    await vi.waitFor(() => expect(button).toHaveAccessibleDescription(reason))
    await userEvent.click(button)

    expect(button).toHaveAttribute('aria-disabled', 'true')
    expect(screen.getByText(reason)).toBeVisible()
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('reads Propose again when a projection exists', async () => {
    show({ offer: 'again' })

    expect(await screen.findByRole('button', { name: 'Propose again' })).toBeVisible()
  })

  it('follows a run that was already working and offers no second one', async () => {
    show({ active: [proposing()] })

    expect(await screen.findByRole('heading', { level: 2, name: /NKE/ })).not.toHaveFocus()
    expect(screen.queryByRole('button', { name: /^Propose/ })).toBeNull()
  })
})

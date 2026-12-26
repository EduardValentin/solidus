import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { Button } from '../../ui/Button.tsx'
import { StartRunDialog } from './StartRunDialog.tsx'
import { run } from './testing.ts'

const kinds = { kinds: [{ kind: 'close_gaps', default_budget_usd: 3 }], budget_limit_usd: 50 }

function Opener({ onStarted }: { onStarted: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button onClick={() => setOpen(true)}>Close gaps</Button>
      {open && (
        <StartRunDialog title="Close gaps" sentence="The collector reads the filed statements." kind="close_gaps"
          company="NKE" request={{}} onStarted={onStarted} onClose={() => setOpen(false)} />
      )}
    </>
  )
}

async function openDialog() {
  const fetched = serve((method) => (method === 'POST' ? run({ status: 'queued' }) : kinds))
  const onStarted = vi.fn()
  renderWithClient(<Opener onStarted={onStarted} />)
  await userEvent.click(screen.getByRole('button', { name: 'Close gaps' }))
  const budget = screen.getByRole('spinbutton', { name: 'Budget, in estimated dollars' })
  await vi.waitFor(() => expect(budget).toHaveValue(3))
  const posted = () => fetched.mock.calls.filter(([, init]) => init?.method === 'POST')
  return { budget, onStarted, posted }
}

describe('StartRunDialog', () => {
  it('shows the default budget of the kind', async () => {
    await openDialog()

    expect(screen.getByRole('dialog', { name: 'Close gaps' })).toHaveTextContent(
      'The collector reads the filed statements.',
    )
  })

  it('refuses an amount above the limit', async () => {
    const { budget, posted } = await openDialog()

    await userEvent.clear(budget)
    await userEvent.type(budget, '51{Enter}')

    expect(budget).toHaveAccessibleDescription('Give an amount above $0.00 and at most $50.00.')
    expect(posted()).toEqual([])
  })

  it('starts the run with the amount given', async () => {
    const { budget, onStarted, posted } = await openDialog()

    await userEvent.clear(budget)
    await userEvent.type(budget, '1.25')
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    await vi.waitFor(() => expect(onStarted).toHaveBeenCalledWith(run({ status: 'queued' })))
    expect(JSON.parse(posted()[0][1]?.body as string)).toEqual({
      kind: 'close_gaps',
      company: 'NKE',
      request: {},
      budget_usd: 1.25,
    })
  })

  it('returns focus to the button when closed', async () => {
    await openDialog()

    await userEvent.click(screen.getByRole('button', { name: 'Close' }))

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByRole('button', { name: 'Close gaps' })).toHaveFocus()
  })
})

import { fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useEffect, useRef, useState } from 'react'
import { describe, expect, it } from 'vitest'

import type { Run } from '../../api/runs.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { Button } from '../../ui/Button.tsx'
import { run } from './testing.ts'
import { useRunAsk } from './useRunAsk.tsx'

const kinds = { kinds: [{ kind: 'close_gaps', default_budget_usd: 3 }], budget_limit_usd: 50 }

function Page() {
  const [started, setStarted] = useState<Run>()
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => heading.current?.focus(), [started])
  const { ask, dialog } = useRunAsk(setStarted)

  return (
    <main tabIndex={-1}>
      <Button>Data gaps</Button>
      {!started && (
        <Button onClick={() => ask({ title: 'Close gaps', sentence: 'Reads.', kind: 'close_gaps', company: 'NKE', request: {} })}>
          Close gaps
        </Button>
      )}
      {started && (
        <h2 ref={heading} tabIndex={-1}>
          The run
        </h2>
      )}
      {dialog}
    </main>
  )
}

async function openDialog(answer: () => unknown = () => run({ status: 'queued' })) {
  serve((method) => (method === 'POST' ? answer() : kinds))
  renderWithClient(<Page />)
  // As in WebKit, where a pressed button does not take the focus.
  screen.getByRole('main').focus()
  fireEvent.click(screen.getByRole('button', { name: 'Close gaps' }))
  const budget = await screen.findByRole('spinbutton')
  await waitFor(() => expect(budget).toHaveValue(3))
  return userEvent.setup()
}

describe('a run being started', () => {
  it('leaves the focus on the heading of the run once the dialog has closed', async () => {
    const user = await openDialog()

    await user.click(screen.getByRole('button', { name: 'Start' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    await new Promise((done) => setTimeout(done, 20))

    expect(screen.getByRole('heading', { name: 'The run' })).toHaveFocus()
  })

  it('cannot be cancelled while it is asked for, and is followed once it has started', async () => {
    let answer = () => {}
    const user = await openDialog(
      () => new Promise((resolve) => (answer = () => resolve(run({ status: 'queued' })))),
    )

    await user.click(screen.getByRole('button', { name: 'Start' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await user.keyboard('{Escape}')
    expect(screen.getByRole('dialog')).toBeInTheDocument()

    answer()
    expect(await screen.findByRole('heading', { name: 'The run' })).toBeInTheDocument()
  })
})

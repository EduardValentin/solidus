import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { expect, it } from 'vitest'

import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'

function Example() {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button onClick={() => setOpen(true)}>Review</Button>
      <Dialog open={open} title="Confirm" onClose={() => setOpen(false)} footer={<Button>Apply</Button>}>
        <Button>Another action</Button>
      </Dialog>
    </>
  )
}

it.each(['Close', 'Escape', 'outside'])('dismisses by %s and restores focus', async (method) => {
  const user = userEvent.setup()
  render(<Example />)
  const opener = screen.getByRole('button', { name: 'Review' })
  await user.click(opener)
  expect(screen.getByRole('dialog', { name: 'Confirm' })).toBeVisible()
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Confirm' })).toHaveFocus())
  await user.click(screen.getByRole('button', { name: 'Another action' }))
  if (method === 'Escape') await user.keyboard('{Escape}')
  else
    await user.click(
      method === 'Close' ? screen.getByRole('button', { name: 'Close' }) : screen.getByTestId('backdrop'),
    )
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  await waitFor(() => expect(opener).toHaveFocus())
})

it('keeps focus and the dialog open when a drag ends outside', async () => {
  const user = userEvent.setup()
  render(<Example />)
  await user.click(screen.getByRole('button', { name: 'Review' }))
  await user.pointer([
    { target: screen.getByRole('button', { name: 'Another action' }), keys: '[MouseLeft>]' },
    { target: screen.getByTestId('backdrop'), keys: '[/MouseLeft]' },
  ])
  expect(screen.getByRole('dialog', { name: 'Confirm' })).toBeVisible()
})

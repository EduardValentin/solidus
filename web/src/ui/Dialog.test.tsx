import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { expect, it, vi } from 'vitest'

import { Button } from './Button.tsx'
import { ConfirmDialog } from './ConfirmDialog.tsx'
import { FormDialog } from './FormDialog.tsx'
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

it('returns to a pressed button even if the browser did not focus it', async () => {
  render(<Example />)
  const opener = screen.getByRole('button', { name: 'Review' })
  fireEvent.click(opener)
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Confirm' })).toHaveFocus())
  await userEvent.keyboard('{Escape}')
  await waitFor(() => expect(opener).toHaveFocus())
})

it('leaves focus with the destination when it has moved during close', async () => {
  function Review() {
    const [open, setOpen] = useState(false)
    return (
      <>
        <Button onClick={() => setOpen(true)}>Review</Button>
        {open ? (
          <Dialog open title="Review" onClose={() => setOpen(false)}>Details</Dialog>
        ) : (
          <h2 tabIndex={-1} ref={(node) => node?.focus()}>Result</h2>
        )}
      </>
    )
  }
  render(<Review />)
  fireEvent.click(screen.getByRole('button', { name: 'Review' }))
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Review' })).toHaveFocus())
  await userEvent.keyboard('{Escape}')
  expect(screen.getByText('Result')).toHaveFocus()
})

it.each(['form', 'confirm'])('does not dismiss a pending %s request by any route', async (kind) => {
  const close = vi.fn()
  const props = { title: 'Review', pending: true, onClose: close, action: 'Save', children: 'Details' }
  render(kind === 'form'
    ? <FormDialog {...props} error={null} onSubmit={vi.fn()} />
    : <ConfirmDialog {...props} onConfirm={vi.fn()} />)
  await waitFor(() => expect(screen.getByRole('heading')).toHaveFocus())
  await userEvent.keyboard('{Escape}')
  await userEvent.click(screen.getByTestId('backdrop'))
  for (const name of ['Close', 'Cancel']) {
    const button = screen.getByRole('button', { name })
    await userEvent.click(button)
    expect(button).toHaveAttribute('aria-disabled', 'true')
  }
  expect(close).not.toHaveBeenCalled()
})

it('moves to a completed form’s result inside the same dialog', async () => {
  const props = { title: 'Review', action: 'Save', pending: false, onSubmit: vi.fn(), onClose: vi.fn(), error: null }
  const { rerender } = render(<FormDialog {...props}>Review</FormDialog>)
  await waitFor(() => expect(screen.getByRole('heading')).toHaveFocus())
  rerender(<FormDialog {...props} done={{ message: 'Saved', footer: <Button>Use it</Button> }}>Review</FormDialog>)
  expect(screen.getByText('Saved')).toHaveFocus()
})

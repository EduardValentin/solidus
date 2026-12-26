import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { BudgetDialog } from './BudgetDialog.tsx'

const open = (onConfirm = vi.fn(), pending = false) => {
  render(
    <BudgetDialog
      title="Close gaps"
      sentence="The collector reads."
      label="Budget"
      action="Start"
      initial={3}
      limit={50}
      pending={pending}
      refusal={null}
      onConfirm={onConfirm}
      onClose={() => {}}
    />,
  )
  return onConfirm
}

describe('BudgetDialog', () => {
  it('stops waiting and blocks submission if the limit cannot be read', async () => {
    const onConfirm = vi.fn()
    render(
      <BudgetDialog
        title="Close gaps"
        sentence="Collect."
        label="Budget"
        action="Start"
        initial={undefined}
        limit={undefined}
        pending={false}
        refusal={new Error('Offline')}
        onConfirm={onConfirm}
        onClose={() => {}}
      />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('Offline')
    const button = screen.getByRole('button', { name: 'Start' })
    expect(button).toHaveAttribute('aria-disabled', 'true')
    expect(button).not.toHaveAttribute('aria-busy')
    await userEvent.click(button)
    await userEvent.type(screen.getByRole('spinbutton'), '2{Enter}')
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('confirms the amount typed', async () => {
    const onConfirm = open()
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Close gaps' })).toHaveFocus())

    await userEvent.clear(screen.getByRole('spinbutton', { name: 'Budget' }))
    await userEvent.type(screen.getByRole('spinbutton', { name: 'Budget' }), '1.5{Enter}')

    expect(onConfirm).toHaveBeenCalledWith(1.5)
  })

  it('says which amounts pass instead of confirming another', async () => {
    const onConfirm = open()
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Close gaps' })).toHaveFocus())

    await userEvent.clear(screen.getByRole('spinbutton', { name: 'Budget' }))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    expect(screen.getByRole('spinbutton')).toHaveAccessibleDescription('Give an amount above $0.00 and at most $50.00.')
    expect(screen.getByRole('spinbutton')).toHaveAttribute('aria-invalid', 'true')
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('does not confirm twice while the first is on its way', async () => {
    const onConfirm = open(vi.fn(), true)

    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    expect(screen.getByRole('button', { name: 'Start' })).toHaveAttribute('aria-disabled', 'true')
    expect(onConfirm).not.toHaveBeenCalled()
  })
})

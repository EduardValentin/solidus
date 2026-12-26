import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { expect, it, vi } from 'vitest'

import { Masthead } from './Masthead.tsx'

it('uses the menu on narrow screens and carries activity into its links', async () => {
  render(
    <MemoryRouter>
      <Masthead onSkip={vi.fn()} destinations={[{ label: 'Runs', to: '/runs', current: true, activity: 2 }]} />
    </MemoryRouter>,
  )
  const trigger = screen.getByRole('button', { name: 'Menu, Run in progress' })
  await userEvent.click(trigger)
  const dialog = screen.getByRole('dialog', { name: 'Menu' })
  const runs = within(dialog).getByRole('link', { name: 'Runs, 2 waiting or working' })
  expect(runs).toHaveAttribute('aria-current', 'page')
  await userEvent.click(runs)
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
})
